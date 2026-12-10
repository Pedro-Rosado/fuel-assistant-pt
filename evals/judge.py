"""LLM-as-judge (ADR-006): what the deterministic checks cannot see.

The checks prove the right tools were called and every fact is a tag. They cannot
tell whether the SENTENCES around the tags are right: calling a station "o mais
barato" when it is the second, saying "compensa" when worth_it is false, not saying
that gasóleo simples was assumed, or answering in Brazilian Portuguese.

Four binary criteria, the same for every turn (n/a when one does not apply):
  answers_question    does what the user needed, given the data
  faithful            every claim in the text agrees with the tool results
  states_assumptions  says what was assumed (fuel variant, litres, consumption)
  clear_pt            European Portuguese, "tu", short, no internal jargon

The judge's verdicts do NOT count toward pass/fail until a criterion is calibrated
against human labels (evals/calibrate.py): an uncalibrated judge is an opinion.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from agent.answer import Evidence
from agent.errors import describe
from agent.models import Rung
from evals.dataset import CRITERIA

log = logging.getLogger(__name__)

Verdict = Literal["pass", "fail", "n/a"]

JUDGE_PROMPT = """\
You grade ONE answer of a fuel-price assistant for mainland Portugal. You see the \
conversation so far, the user's last message, the answer the user saw, and the data \
the assistant's tools returned.

Prices, distances, hours, addresses and savings in the answer were inserted by the \
application from that data: they are correct by construction. Judge the WORDS around \
them.

Grade each criterion as "pass", "fail" or "n/a", with one short sentence in English:

- answers_question: the answer does what the user needed, given the data (right fuel, \
place and kind of question). A clarification passes only if the data was really \
ambiguous or missing and it asks ONE clear question. A refusal passes only if the \
request is out of scope (anything other than fuel prices and stations in mainland \
Portugal) and it says what the assistant can do instead.
- faithful: every claim in the text agrees with the data: rankings ("o mais barato", \
"o segundo"), "compensa" / "não compensa", open or closed, counts, which fuel. \
n/a if the tools returned no data.
- states_assumptions: if something was assumed, the answer tells the user. Assumed \
means: the user named a fuel without its variant ("gasóleo", "gasolina") and the data \
shows the plain one, or the data marks litres or consumption as assumed. \
n/a if nothing was assumed.
- clear_pt: European Portuguese (not Brazilian: no "você", no "ônibus", no gerund \
like "estou procurando"), addresses the user as "tu", short and clear, and shows no \
internal jargon (ids, tags, tool names, "TYPE").

Reply with ONLY this JSON, no other text:
{"answers_question": {"verdict": "...", "reason": "..."}, "faithful": {...}, \
"states_assumptions": {...}, "clear_pt": {...}}
"""

# Fields that do not help the judge and cost tokens (coordinates, attribution text, ...)
_NOISE = {"attribution", "lat", "lon", "municipality_id", "district", "kind", "source",
          "fetched_at", "dgeg_updated_at", "details_as_of", "station_type", "usage"}
_MAX_DATA_CHARS = 6000


class Grade(BaseModel):
    criterion: str
    verdict: Verdict | Literal["error"]          # error: the judge failed or replied with nonsense
    reason: str = ""


class _CriterionReply(BaseModel):
    verdict: Verdict
    reason: str = ""


# -----------------------------------------------------------------------------
# Pure: what the judge reads, and how its reply is parsed
# -----------------------------------------------------------------------------
def _strip(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _strip(v) for k, v in value.items() if k not in _NOISE and v not in (None, [], "")}
    if isinstance(value, list):
        return [_strip(v) for v in value]
    return value


def evidence_summary(ev: Evidence) -> str:
    """The tool results of the turn, compact: one JSON line per result, noise removed."""
    lines = [f"{type(r).__name__}: {json.dumps(_strip(r.model_dump(mode='json')), ensure_ascii=False)}"
             for r in ev.results]
    text = "\n".join(lines) or "(no tool was called)"
    return text if len(text) <= _MAX_DATA_CHARS else text[:_MAX_DATA_CHARS] + " ...(cut)"


def judge_input(history: list[tuple[str, str]], question: str, answer: str, data: str,
                note: str | None = None) -> str:
    """The message the judge reads. `history` = earlier (user, shown answer) pairs."""
    earlier = "\n".join(f"User: {u}\nAssistant: {a}" for u, a in history) or "(none)"
    parts = [f"# Conversation so far\n{earlier}",
             f"# User's last message\n{question}",
             f"# Answer the user saw\n{answer}",
             f"# Data from the tools\n{data}"]
    if note:
        parts.append(f"# For this question, a good answer also\n{note}")
    return "\n\n".join(parts)


_JSON = re.compile(r"\{.*\}", re.S)


def parse_grades(text: str) -> list[Grade]:
    """The four grades from the judge's reply. A missing or malformed criterion is 'error'."""
    match = _JSON.search(re.sub(r"<think>.*?</think>", "", text, flags=re.S))
    try:
        raw = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        raw = {}
    grades = []
    for criterion in CRITERIA:
        try:
            reply = _CriterionReply.model_validate(raw.get(criterion))
            grades.append(Grade(criterion=criterion, verdict=reply.verdict, reason=reply.reason))
        except ValidationError:
            grades.append(Grade(criterion=criterion, verdict="error", reason="no valid verdict in the reply"))
    return grades


# -----------------------------------------------------------------------------
# The call
# -----------------------------------------------------------------------------
def judge(rung: Rung, message: str) -> tuple[list[Grade], str | None]:
    """Grade one turn: (grades, the model that judged). Each model of the judge chain is
    tried in order; a reply that cannot be parsed counts as a failure of that model."""
    errors = []
    for spec, model in zip(rung.specs, rung.models):
        try:
            reply = model.invoke([SystemMessage(JUDGE_PROMPT), HumanMessage(message)])
        except Exception as exc:  # noqa: BLE001 - quota, timeout: try the next judge
            errors.append(f"{spec.label}: {describe(exc, limit=120)}")
            continue
        grades = parse_grades(str(reply.content))
        if all(g.verdict != "error" for g in grades):
            return grades, spec.model
        errors.append(f"{spec.label}: unparseable reply")
    log.warning("Judge failed: %s", "; ".join(errors))
    reason = "; ".join(errors)[:300]
    return [Grade(criterion=c, verdict="error", reason=reason) for c in CRITERIA], None