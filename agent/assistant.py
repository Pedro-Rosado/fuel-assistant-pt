"""The assistant: one question in, one validated answer out (ADR-003 + ADR-004).

    for each rung of the ladder (medium, then large):
        for attempt 1 and 2:
            run the agent (model <-> tools loop; provider fallback inside the rung)
            validate the final text against the Evidence the tools collected
            valid?   -> render it and return
            invalid? -> attempt 2 gets the validator's errors and rewrites
        still invalid -> climb to the next rung
    nothing valid -> deterministic fallback built from the Evidence (never unvalidated text)

Two failure types, two remedies:
  * availability (429, 5xx, timeout): ModelFallbackMiddleware, inside the rung;
    if every provider of a rung fails, the exception sends us to the next rung.
  * quality (validator rejects): retry once with the errors, then the next rung.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field

import psycopg
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from agent.agent_tools import AGENT_TOOLS, AgentContext
from agent.answer import FinalAnswer, fallback, render, style_errors, validate
from agent.errors import describe
from agent.models import Rung, load_ladder
from agent.prompts import SYSTEM_PROMPT

log = logging.getLogger(__name__)

ATTEMPTS_PER_RUNG = 2       # first try + one retry with the validator's errors (ADR-004)
RECURSION_LIMIT = 12        # max graph steps per attempt: stops a model stuck in a tool loop

# Some models (Qwen in thinking mode) put their reasoning inside <think>...</think>.
_THINK = re.compile(r"<think>.*?</think>", re.S)


@dataclass
class Trace:
    """What happened, for logs, observability and tests."""

    rung: str | None = None              # rung that produced the shown answer (None = fallback)
    model: str | None = None             # model that wrote it, as the provider reports it
    primary: str | None = None           # first model of that rung: if `model` differs, the chain fell back
    attempts: int = 0                    # total agent runs
    tool_calls: list[str] = field(default_factory=list)                 # readable: "find_cheapest_nearby(place='Braga')"
    calls: list[dict] = field(default_factory=list)                      # structured: {"name": ..., "args": {...}}
    rejections: list[list[str]] = field(default_factory=list)   # validator errors per failed attempt
    errors: list[str] = field(default_factory=list)              # provider / runtime failures (root cause)
    model_calls: int = 0                 # model responses, over all attempts (each one costs quota)
    tokens_in: int = 0                   # as counted by the providers (usage_metadata)
    tokens_cached: int = 0               # part of tokens_in served from the provider's prompt cache
    tokens_out: int = 0
    seconds: float = 0.0


@dataclass
class AssistantReply:
    answer: FinalAnswer
    trace: Trace
    model_text: str | None = None        # the validated text WITH tags (None = fallback); for memory


def _final_text(messages: list[BaseMessage]) -> str:
    """The model's last message, without hidden reasoning."""
    last = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    return _THINK.sub("", last.text if last else "").strip()


def _model_name(messages: list[BaseMessage]) -> str | None:
    """The model behind the last answer. Inside a rung the provider chain may have
    switched models silently; the response metadata says which one really answered."""
    last = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    meta = last.response_metadata if last else {}
    return meta.get("model_name") or meta.get("model")


def _count_usage(trace: Trace, messages: list[BaseMessage]) -> None:
    """Add the tokens the providers report for these model responses. Every response
    re-sends the whole context (prompt, tools, history, tool results): this is what
    the tokens-per-minute quotas count, except the part served from the provider's
    prompt cache (Groq does not count cached tokens toward its limits)."""
    for m in messages:
        if isinstance(m, AIMessage):
            trace.model_calls += 1
            usage = m.usage_metadata or {}
            trace.tokens_in += usage.get("input_tokens", 0)
            trace.tokens_cached += (usage.get("input_token_details") or {}).get("cache_read", 0)
            trace.tokens_out += usage.get("output_tokens", 0)


def _correction(errors: list[str]) -> HumanMessage:
    """What the model reads when its answer was rejected."""
    bullet_list = "\n".join(f"- {e}" for e in errors)
    return HumanMessage(
        "Your previous answer was rejected by the validator:\n"
        f"{bullet_list}\n"
        "Rewrite the final answer only. Start with the TYPE line, use tags for every fact, "
        "use only ids that appear in the tool results above. Do not call tools again unless needed."
    )


def _build_agent(rung: Rung):
    middleware = [rung.fallback_middleware] if rung.fallback_middleware else []
    return create_agent(model=rung.primary, tools=AGENT_TOOLS, system_prompt=SYSTEM_PROMPT,
                        middleware=middleware, context_schema=AgentContext)


def ask(question: str, conn: psycopg.Connection, *, shared_location: tuple[float, float] | None = None,
        history: list[BaseMessage] | None = None, ladder: list[Rung] | None = None,
        context: AgentContext | None = None, callbacks: list | None = None) -> AssistantReply:
    """Answer one user question. Always returns a validated or deterministic answer.

    Args:
        question:        what the user wrote.
        conn:            database connection (autocommit).
        shared_location: (lat, lon) shared by the user, if any.
        history:         previous messages of this conversation (for follow-ups).
        ladder:          model ladder; loaded from models.yaml when omitted (tests inject fakes).
        context:         pre-built AgentContext (tests inject fake clients).
        callbacks:       LangChain callbacks, e.g. the Langfuse handler (server/tracing.py);
                         only the public API passes them, so evaluations are never traced.
    """
    started = time.monotonic()
    trace = Trace()
    ladder = ladder if ladder is not None else load_ladder()
    ctx = context or AgentContext(conn=conn, shared_location=shared_location)
    ctx.question = question                      # tools check numbers the model says the user gave
    base = list(history or []) + [HumanMessage(question)]

    for rung in ladder:
        agent = _build_agent(rung)
        messages = base                          # each rung starts from the user's question
        for attempt in range(1, ATTEMPTS_PER_RUNG + 1):
            trace.attempts += 1
            try:
                result = agent.invoke({"messages": messages}, context=ctx,
                                      config={"recursion_limit": RECURSION_LIMIT, "callbacks": callbacks or []})
            except Exception as exc:  # noqa: BLE001 - every provider of the rung failed, or a loop
                trace.errors.append(f"{rung.name}#{attempt}: {describe(exc)}")
                log.warning("Rung %s attempt %s failed: %s", rung.name, attempt, describe(exc))
                break                            # availability problem: go to the next rung

            new = result["messages"][len(messages):]          # a retry returns the old messages too
            _count_usage(trace, new)
            calls = [{"name": c["name"], "args": c["args"]}
                     for m in new if isinstance(m, AIMessage) for c in m.tool_calls]
            trace.calls += calls
            trace.tool_calls += [f"{c['name']}({', '.join(f'{k}={v!r}' for k, v in c['args'].items())})"
                                 for c in calls]
            text = _final_text(result["messages"])
            errors = validate(text, ctx.evidence) or style_errors(text, ctx.evidence)   # grounded, then readable
            if not errors:
                trace.rung = rung.name
                trace.model = _model_name(result["messages"])
                trace.primary = rung.specs[0].model
                trace.seconds = round(time.monotonic() - started, 2)
                return AssistantReply(render(text, ctx.evidence), trace, model_text=text)

            trace.rejections.append(errors)
            log.info("Rung %s attempt %s rejected: %s", rung.name, attempt, errors)
            messages = result["messages"] + [_correction(errors)]   # retry sees its own work

    # Nothing valid from any model: build the answer from the tool results alone.
    trace.seconds = round(time.monotonic() - started, 2)
    return AssistantReply(fallback(ctx.evidence, ctx.question), trace)