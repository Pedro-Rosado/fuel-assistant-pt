"""The system prompt must agree with the validator: same tags, same response types,
and its examples must obey the rules they teach (a bad example teaches a bad habit)."""

import re

from agent.answer.validate import _FREE_FACT, _TAG_ARITY, TAG, TYPES
from agent.prompts import SYSTEM_PROMPT

# The example answers: each "TYPE: ..." block up to the next blank line
EXAMPLES = re.findall(r"(TYPE: \w+\n.+?)(?:\n\n|\Z)", SYSTEM_PROMPT.split("# Examples")[1], re.S)


# {doc:ID} reaches the prompt with the search_erse tool (ADR-005, stage 4); until then the
# model cannot get a passage to cite, so the tag is not taught.
NOT_YET_IN_PROMPT = {"doc"}


def test_every_tag_kind_is_documented():
    for kind in set(_TAG_ARITY) - NOT_YET_IN_PROMPT:
        assert "{" + kind + ":" in SYSTEM_PROMPT, f"tag {kind} missing from the prompt"


def test_every_response_type_is_documented():
    for t in TYPES:
        assert f"- {t}:" in SYSTEM_PROMPT


def test_examples_cover_the_main_types():
    types = {e.split("\n")[0].split(":")[1].strip() for e in EXAMPLES}
    assert {"answer", "clarification", "refusal"} <= types


def test_examples_use_tags_correctly():
    for example in EXAMPLES:
        for kind, raw in TAG.findall(example):
            assert kind in _TAG_ARITY
            assert len(raw.split(":")) == _TAG_ARITY[kind]
            assert all(part.isdigit() for part in raw.split(":"))


def test_examples_never_type_facts_by_hand():
    for example in EXAMPLES:
        body = TAG.sub(" ", example)
        assert not _FREE_FACT.search(body), f"example types a fact by hand: {example!r}"


def test_prompt_is_a_constant():
    """Identical in every call, so the provider's prompt cache can serve it: no date,
    no time, nothing per user (the size budget is in tests/test_token_budget.py)."""
    import agent.prompts as prompts
    assert isinstance(prompts.SYSTEM_PROMPT, str)
    assert not hasattr(prompts, "system_prompt")              # no function that could add the time
    assert not re.search(r"\b20\d\d-\d\d-\d\d\b", SYSTEM_PROMPT)


def test_examples_follow_the_presentation_rules():
    """Rule 7 (agent/answer/style.py): no tables, and {worth} written as a sentence of its own."""
    from agent.answer.style import _worth_alone
    for example in EXAMPLES:
        body = example.split("\n", 1)[1]
        assert "|" not in TAG.sub(" ", body), f"example uses '|': {example!r}"
        assert not _worth_alone(body), f"example puts {{worth}} inside a sentence: {example!r}"
