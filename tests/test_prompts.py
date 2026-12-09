"""The system prompt must agree with the validator: same tags, same response types,
and its examples must obey the rules they teach (a bad example teaches a bad habit)."""

import re

from agent.answer.validate import _FREE_FACT, _TAG_ARITY, TAG, TYPES
from agent.prompts import SYSTEM_PROMPT, system_prompt

# The example answers: each "TYPE: ..." block up to the next blank line
EXAMPLES = re.findall(r"(TYPE: \w+\n.+?)(?:\n\n|\Z)", SYSTEM_PROMPT.split("# Examples")[1], re.S)


def test_every_tag_kind_is_documented():
    for kind in _TAG_ARITY:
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


def test_prompt_stays_short():
    # Sent with every model call: about 4 characters per token -> keep under ~1,200 tokens
    assert len(system_prompt()) < 4800


def test_current_time_is_included():
    assert "Current date and time in Portugal" in system_prompt()