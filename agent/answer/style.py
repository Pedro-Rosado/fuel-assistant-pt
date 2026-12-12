"""Presentation rules (ADR-004, rule 7). Deterministic: no model involved.

The grounding validator (validate.py) checks that every fact comes from a tool. These
rules check that the text AROUND the tags still reads as Portuguese once the tags are
filled in. The first calibration of the LLM judge (ADR-006, 2026-12-11) showed that the
judge passes broken text ("**Intermarché X** Intermarché X | 1,669 €/l", "+6 min de
desvio de desvio", "– o poupas 10,99 €"), so these defects are caught here instead.

Only run on text that passed `validate`: every tag then has its value.
Errors are written for the model, like the validator's, so a retry can fix them.
"""

from __future__ import annotations

import re

from agent.answer.evidence import Evidence
from agent.answer.render import fill
from agent.answer.validate import TAG, split_type

_STATION_TAG = re.compile(r"\{station:(\d+)\}")
_WORTH_TAG = re.compile(r"\{(?:worth|open):\d+\}")       # whole sentences: {worth} and {open}
_LIST_MARK = re.compile(r"(\d+\.|-|\*)")                      # a tag may start a list item
_SEPARATORS = " \t|:-–—,"                                   # what models put between a tag and a typed name

# The same words twice in a row: "de desvio de desvio", "Santa Clara Santa Clara".
# The first word must start with a letter, so repeated numbers are not matched.
_REPEATED = re.compile(r"\b([^\W\d_]\w*(?:\s+\w+){0,5})\s+\1\b", re.IGNORECASE)
# A preposition before a tag value that already starts with one: "a ao km 2,5 do percurso"
_DOUBLE_PREPOSITION = re.compile(r"\ba\s+(?:ao|aos|à|às)\b", re.IGNORECASE)
# A sentence that starts in lowercase: "... em linha reta. poupas 8,60 €"
_LOWER_START = re.compile(r"(?:^|[.!?]\s+)([a-zà-ÿ])")


def _plain(text: str) -> str:
    """Rendered text without Markdown emphasis, as the user reads it."""
    return text.replace("**", "").replace("_", "")


def _typed_names(body: str, ev: Evidence) -> list[str]:
    """{station:ID} followed by the station's name typed by hand: the name shows twice."""
    errors = []
    for match in _STATION_TAG.finditer(body):
        name = " ".join((ev.stations.get(int(match.group(1)), {}).get("name") or "").split())
        after = " ".join(body[match.end():match.end() + len(name) + 10].lstrip(_SEPARATORS).split())
        if name and after.casefold().startswith(name.casefold()):
            errors.append(f"{match.group(0)} is followed by the name typed by hand ('{name}'): "
                          "the tag already shows the name, write it only once")
    return errors


def _worth_alone(body: str) -> list[str]:
    """{worth:ID} and {open:ID} are whole sentences: each must start and end a sentence (or a list item)."""
    errors = []
    for match in _WORTH_TAG.finditer(body):
        before = body[:match.start()].split("\n")[-1].strip()
        after = body[match.end():].lstrip(" ")
        starts = not before or before[-1] in ".!?:" or bool(_LIST_MARK.fullmatch(before))
        ends = not after or after[0] in ".!?\n"
        if not (starts and ends):
            errors.append(f"{match.group(0)} is a whole sentence that already names the station and "
                          f"says yes or no: write it alone, as '{match.group(0)}.'")
    return errors


def style_errors(text: str, ev: Evidence) -> list[str]:
    """All the reasons `text` would read badly once rendered. [] = fine."""
    rtype, body = split_type(text)
    if rtype is None:
        return []                                            # the validator already rejected it
    errors: list[str] = []

    # 7a: sentences, not tables
    if "|" in TAG.sub(" ", body):
        errors.append("do not use '|' or tables: write short sentences")

    # 7b: names typed next to the tag that already shows them
    errors += _typed_names(body, ev)

    # 7c: the worth-it and open-at sentences stand alone
    errors += _worth_alone(body)

    # 7d: what the user reads, once the tags are filled in
    shown = _plain(fill(body, ev))
    for match in _REPEATED.finditer(shown):
        errors.append(f"'{match.group(0)}' repeats words: a tag already writes '{match.group(1)}'")
    for match in _DOUBLE_PREPOSITION.finditer(shown):
        errors.append(f"'{match.group(0)}' doubles the preposition: the tag value already starts with it")
    # Checked on the model's own words only (each tag as "X"): tag values such as
    # addresses ("Av. da Boavista") legitimately have a lowercase word after a period.
    for match in _LOWER_START.finditer(_plain(TAG.sub("X", body))):
        errors.append(f"a sentence starts in lowercase ('{match.group(0).strip()}…'): "
                      "start sentences with a capital letter")
    return errors