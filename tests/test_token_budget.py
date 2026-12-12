"""The fixed context (system prompt + tool schemas) goes with EVERY model call, so it
has a budget: free tiers count tokens per minute. Growing it must be a decision."""

import json

from langchain_core.utils.function_calling import convert_to_openai_tool

from agent.agent_tools import AGENT_TOOLS
from agent.prompts import SYSTEM_PROMPT
from agent.token_budget import tokens

FIXED_BUDGET = 1860          # 2026-12-10: 2,073 -> 1,494 (prompt 765 + schemas 729) after the cut
                             # 2026-12-11: 1,804 (prompt 947 + schemas 857) with search_erse and {doc} (ADR-005)
                             # 2026-12-11: 1,843 (prompt 947 + schemas 896) with sort_by="distance" (nearest first)
                             # 2026-12-11: 1,860 (prompt 964 + schemas 896) with {open:ID}: no headroom left


def test_fixed_context_stays_within_budget():
    prompt = tokens(SYSTEM_PROMPT)
    schemas = tokens(json.dumps([convert_to_openai_tool(t) for t in AGENT_TOOLS], ensure_ascii=False))
    assert prompt + schemas <= FIXED_BUDGET, f"prompt {prompt} + schemas {schemas} tokens: over budget"