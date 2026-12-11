"""Where do the tokens of one model call go? (ADR-003)

    python -m agent.token_budget

Every model call re-sends the whole context: system prompt, tool schemas, the
remembered turns and, for the answer, the tool results. Free tiers count tokens per
minute (Groq: 8,000 per model), so this is the budget to cut. Counts use the GPT-OSS
tokenizer (o200k_base); other models differ by a few percent.

The tool results are REAL: this calls every tool once (DGEG, ORS, database, Gemini
embeddings for search_erse), but never a model.
"""

from __future__ import annotations

import json

import psycopg
import tiktoken
from langchain_core.utils.function_calling import convert_to_openai_tool

from agent import config
from agent.agent_tools import (AGENT_TOOLS, AgentContext, run_check_worth_it, run_cheapest_nearby,
                               run_cheapest_on_route, run_search_erse, run_station_info)
from agent.prompts import SYSTEM_PROMPT

_ENCODING = tiktoken.get_encoding("o200k_base")

# A typical remembered turn (memory keeps answers without facts)
_TURN = ("gasóleo mais barato em Matosinhos",
         "TYPE: answer\nAssumi gasóleo simples. O mais barato é o PETROPRIX Matosinhos 2, a [preço], "
         "a [distância]. A seguir vem o PLENERGY - MATOSINHOS I, a [preço].")


def tokens(text: str) -> int:
    return len(_ENCODING.encode(text))


def _tool_results(conn: psycopg.Connection) -> dict[str, int]:
    """Tokens of each tool's reply to the model, from one real call each."""
    ctx = AgentContext(conn=conn)
    calls = {
        "find_cheapest_nearby": lambda: run_cheapest_nearby(ctx, "Matosinhos", "gasoleo_simples", 5),
        "check_worth_it": lambda: run_check_worth_it(ctx, None, None, None),       # uses the search above
        "find_cheapest_on_route": lambda: run_cheapest_on_route(ctx, "Braga", "Porto", "gasoleo_simples"),
        "get_station_info": lambda: run_station_info(ctx, "BP Circunvalação", None, None),
        "search_erse": lambda: run_search_erse(ctx, "quanto do preço do gasóleo são impostos?"),
    }
    return {name: tokens(json.dumps(call(), ensure_ascii=False)) for name, call in calls.items()}


def main() -> None:
    prompt = tokens(SYSTEM_PROMPT)
    schemas = tokens(json.dumps([convert_to_openai_tool(t) for t in AGENT_TOOLS], ensure_ascii=False))
    history = config.MEMORY_TURNS * (tokens(_TURN[0]) + tokens(_TURN[1]))
    with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
        results = _tool_results(conn)

    fixed = prompt + schemas                       # in EVERY call
    print(f"{'Part of the context':40} {'tokens':>7}")
    print(f"{'system prompt':40} {prompt:>7}")
    print(f"{f'tool schemas ({len(AGENT_TOOLS)} tools)':40} {schemas:>7}")
    print(f"{f'history ({config.MEMORY_TURNS} remembered turns)':40} {history:>7}")
    for name, n in results.items():
        print(f"{'result: ' + name:40} {n:>7}")

    # A question costs (at least) two calls: one that picks the tool, one that answers.
    first = fixed + history + 20                   # + the question
    second = first + 60 + max(results.values())    # + the tool call + the largest tool result
    print(f"\nCall 1 (choose the tool):  ~{first:,} tokens in")
    print(f"Call 2 (write the answer): ~{second:,} tokens in")
    print(f"One question:              ~{first + second:,} tokens in"
          f"  -> ~{8000 // (first + second)} questions per minute on one Groq model (8,000 TPM)")
    print(f"\nPrompt + schemas are {100 * 2 * fixed / (first + second):.0f}% of a question's tokens: "
          "identical in every call, so a provider's prompt cache can serve them.")


if __name__ == "__main__":
    main()