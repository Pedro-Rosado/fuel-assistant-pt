"""The evaluation dataset must be valid, agree with the agent's tools, and never
overlap with the prompt's examples (an eval that the prompt already answers
measures memory, not ability)."""

import re
from difflib import SequenceMatcher

import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool

from agent.agent_tools import AGENT_TOOLS, FUELS
from agent.prompts import SYSTEM_PROMPT
from agent.tools.text import fold
from evals.dataset import load_questions

QUESTIONS = load_questions()
ASKS = [turn.ask for q in QUESTIONS for turn in q.turns]

# The user lines of the prompt's examples, e.g. "gasóleo em Santa Marta"
EXAMPLES = re.findall(r"^User: (.+)$", SYSTEM_PROMPT, re.M)


def test_dataset_loads_with_unique_ids():
    assert len(QUESTIONS) == 39               # 30 + 8 ERSE questions (ADR-005) + nearest first
    assert len({q.id for q in QUESTIONS}) == 39


def test_expected_args_exist_on_the_tools():
    params = {t.name: set(convert_to_openai_tool(t)["function"]["parameters"]["properties"]) for t in AGENT_TOOLS}
    for q in QUESTIONS:
        for turn in q.turns:
            for tool, args in turn.expect.args.items():
                assert set(args) <= params[tool], f"{q.id}: {tool} has no argument {set(args) - params[tool]}"
                if "fuel" in args:
                    assert args["fuel"] in FUELS, f"{q.id}: unknown fuel {args['fuel']}"


def test_only_filters_by_id_prefix():
    assert {q.id for q in load_questions(only=["worth", "near-01"])} == {"worth-01", "worth-02", "near-01"}


# -----------------------------------------------------------------------------
# No overlap with the prompt examples
# -----------------------------------------------------------------------------
def _names(text: str) -> set[str]:
    """Proper names in a sentence: capitalised words after the first one ("NorteShopping", "Santa", "Marta")."""
    return {fold(w) for w in re.findall(r"\b[A-ZÀ-Ý][\wÀ-ÿ]+", text.split(" ", 1)[-1])}


@pytest.mark.parametrize("example", EXAMPLES)
def test_no_eval_question_copies_a_prompt_example(example):
    for ask in ASKS:
        similarity = SequenceMatcher(None, fold(example), fold(ask)).ratio()
        assert similarity < 0.8, f"eval {ask!r} is almost the prompt example {example!r}"
        shared = _names(example) & {fold(w) for w in re.findall(r"[\wÀ-ÿ]+", ask)}
        assert not shared, f"eval {ask!r} uses {shared} from the prompt example {example!r}"