"""Grounding validator (ADR-004). Deterministic: no model involved.

Returns a list of errors written for the model, so a retry can fix them.
An empty list means the text may be rendered and shown.
"""

from __future__ import annotations

import re

from agent.answer.evidence import Evidence

TYPES = ("answer", "clarification", "refusal", "unavailable")
TAG = re.compile(r"\{([a-z]+):([^{}]*)\}")
_TYPE_LINE = re.compile(r"^\s*TYPE:\s*([a-z_]+)\s*$", re.IGNORECASE)

# Facts typed by hand outside tags: money, distances, durations, volumes, percentages
# (ADR-005: shares and tax rates come from ERSE passages), clock times.
_FREE_FACT = re.compile(
    r"(\d+(?:[.,]\d+)?\s*(?:€|eur\b|euros?\b|cêntimos?\b|cênt\.?|%|km\b|min\b|minutos?\b|litros?\b|l\b|l/100))"
    r"|(\b\d{1,2}[:h]\d{2}\b)",
    re.IGNORECASE,
)

# Tag kind -> number of ids it takes
_TAG_ARITY = {"station": 1, "price": 2, "distance": 1, "detour": 1, "worth": 1,
              "hours": 1, "open": 1, "services": 1, "address": 1, "doc": 1}
_FACT_TAGS = {"price", "distance", "detour", "worth", "hours", "open"}

# Conversation memory keeps past answers WITHOUT facts: each tag becomes a placeholder.
# Defined here (not in render.py) so the validator can reject a model that copies them.
PLACEHOLDERS = {"price": "[preço]", "distance": "[distância]", "detour": "[desvio]", "worth": "[poupança]",
                "hours": "[horário]", "open": "[aberto?]", "services": "[serviços]", "address": "[morada]",
                "doc": "[ERSE]"}
# Any [bracketed text]: our placeholders, or ones the model invents by imitation
# ("[avaliação de compensação]"). Markdown links "[text](url)" are not matched.
_BRACKETS = re.compile(r"\[[^\[\]\n]{1,60}\](?!\()")


# --- ERSE citations (ADR-005) -------------------------------------------------
# A sentence ends at . ! ? followed by a space and a capital (or a tag), or at a line break.
# Decimal commas and "n.º 562-A" never split a sentence.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Ú{«\"])|\n+")
# Any number as written: 46,819 / 0.43160 / 23 / 562-A/2026/1 (the parts are checked one by one)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    """Numbers in a canonical form: decimal comma, as Portuguese documents print them."""
    return {n.replace(".", ",") for n in _NUMBER.findall(text)}


def _cited_sentences(body: str) -> list[tuple[str, list[int]]]:
    """(sentence, chunk ids it cites) for every sentence with a {doc:ID} tag."""
    found = []
    for sentence in _SENTENCE_END.split(body):
        ids = [int(raw) for kind, raw in TAG.findall(sentence) if kind == "doc" and raw.strip().isdigit()]
        if ids:
            found.append((sentence, ids))
    return found


def _doc_number_errors(body: str, ev: Evidence) -> list[str]:
    """Rule 7 of ADR-005: in a sentence citing {doc:ID}, every number must be printed in the
    cited passage(s). Numbers the model computed or remembered are rejected."""
    errors = []
    for sentence, ids in _cited_sentences(body):
        source = set().union(*(_numbers(ev.docs[i].text + " " + ev.docs[i].heading) for i in ids if i in ev.docs))
        for number in sorted(_numbers(TAG.sub(" ", sentence)) - source):
            errors.append(f"'{number}' is not in the cited ERSE passage {[f'doc:{i}' for i in ids]}: "
                          "copy numbers exactly as the passage prints them, never compute them")
    return errors


def split_type(text: str) -> tuple[str | None, str]:
    """('answer', body) from 'TYPE: answer\\nbody'. Type is None if the line is missing."""
    first, _, rest = text.lstrip().partition("\n")
    match = _TYPE_LINE.match(first)
    if not match:
        return None, text
    return match.group(1).lower(), rest.strip()


def _check_tag(kind: str, args: list[str], ev: Evidence) -> str | None:
    """None if the tag points at a real fact; otherwise the reason."""
    if kind not in _TAG_ARITY:
        return f"unknown tag kind '{kind}'; use one of {sorted(_TAG_ARITY)}"
    if len(args) != _TAG_ARITY[kind] or not all(a.strip().isdigit() for a in args):
        return f"malformed tag {{{kind}:{':'.join(args)}}}: expected {_TAG_ARITY[kind]} numeric id(s)"
    ids = [int(a) for a in args]
    sid = ids[0]
    known = {
        "station": sid in ev.stations,
        "price": tuple(ids) in ev.prices,
        "distance": sid in ev.distances,
        "detour": sid in ev.detours and ev.detours[sid][0] is not None,
        "worth": sid in ev.worth,
        "hours": sid in ev.hours,
        "open": sid in ev.open,
        "services": sid in ev.services,
        "address": bool(ev.stations.get(sid, {}).get("address")),
        "doc": sid in ev.docs,
    }[kind]
    if not known:
        if kind == "open":               # gpt-oss-20b used it for "a que horas fecha?" (eval, 2026-12-12)
            return (f"tag {{open:{args[0]}}} exists only when the user names a time (\"às 23h?\"); "
                    f"for opening hours use {{hours:{args[0]}}}")
        return f"tag {{{kind}:{':'.join(args)}}} refers to data no tool returned in this turn"
    return None


def validate(text: str, ev: Evidence) -> list[str]:
    """All the reasons `text` cannot be shown. [] = grounded."""
    errors: list[str] = []

    # Rule 4: the TYPE line
    rtype, body = split_type(text)
    if rtype is None:
        errors.append("first line must be 'TYPE: answer|clarification|refusal|unavailable'")
    elif rtype not in TYPES:
        errors.append(f"invalid TYPE '{rtype}'; use one of {', '.join(TYPES)}")

    # Rule 1: every tag points at evidence
    tags = TAG.findall(body)
    for kind, raw in tags:
        reason = _check_tag(kind, raw.split(":"), ev)
        if reason:
            errors.append(reason)

    # Rule 2: no facts typed by hand outside tags. A sentence citing an ERSE passage may
    # type numbers, but only those printed in that passage (ADR-005).
    cited = _cited_sentences(body)
    uncited = body
    for sentence, _ in cited:
        uncited = uncited.replace(sentence, " ")
    for match in _FREE_FACT.finditer(TAG.sub(" ", uncited)):
        errors.append(f"'{match.group(0).strip()}' is typed by hand; use a tag instead")
    errors += _doc_number_errors(body, ev)

    # Rule 1b: braces left after the tags are a broken or invented tag ("{Worth?}" reached a
    # user in production, 2026-12-11): the user must never see a brace
    for match in re.finditer(r"\{[^{}]*\}|[{}]", TAG.sub(" ", body)):
        errors.append(f"'{match.group(0)}' is not a valid tag: write tags exactly as {{kind:ID}}, "
                      f"e.g. {{worth:123}}, or leave it out")

    # Rule 5: placeholders copied (or imitated) from the conversation history are not facts
    for match in _BRACKETS.finditer(body):
        errors.append(f"'{match.group(0)}' is a placeholder, not data; call the tool again and use a tag")

    # Rule 6: an answer needs this turn's tool results; earlier answers are not data
    if rtype == "answer" and not ev.results:
        errors.append("TYPE answer, but no tool was called in this turn: call the tool for fresh data "
                      "(earlier answers in the conversation are not data)")

    # Rule 3: the type is consistent with the evidence
    kinds = {k for k, _ in tags}
    if rtype == "clarification" and not (ev.ambiguous or ev.missing_input or not ev.has_data):
        errors.append("TYPE clarification, but the tools returned an unambiguous result: answer it")
    if rtype == "refusal" and kinds & _FACT_TAGS:
        errors.append("TYPE refusal must not contain price, distance, detour, worth or hours tags")
    if rtype == "unavailable" and not ev.unavailable:
        errors.append("TYPE unavailable, but no tool reported unavailable data")
    if rtype == "answer" and not tags and ev.has_data:
        errors.append("TYPE answer with tool data but no tags: cite the stations with tags"
                      + (", and the ERSE passages with {doc:ID}" if ev.docs else ""))
    # Rule 8: the user named a time ("aberta até à meia-noite?"): only {open:ID} may say yes or
    # no, because the code computed it. A "Sim" next to {hours:ID} reached a user for a station
    # that closes at 23:00 (production, 2026-12-11).
    if rtype == "answer" and ev.open and "open" not in kinds:
        ids = ", ".join(f"{{open:{sid}}}" for sid in ev.open)
        errors.append(f"the user asked about a time: write {ids} alone as a sentence (it says yes or no); "
                      "never answer yes or no yourself")
    if rtype == "answer" and ev.docs and not ev.stations and "doc" not in kinds:
        errors.append("TYPE answer from search_erse must cite at least one passage with {doc:ID}")

    return errors