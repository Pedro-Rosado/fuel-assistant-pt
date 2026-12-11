"""Deterministic checks for one evaluation turn (ADR-006). No model, no network.

Each check is small and named, so the report says exactly what failed:
"tool:check_worth_it" or "arg:find_cheapest_nearby.place", not just "failed".
"""

from __future__ import annotations

from pydantic import BaseModel

from agent.agent_tools import AGENT_TOOLS, fuel_id
from agent.answer import Evidence, FinalAnswer
from agent.answer.validate import TAG
from agent.assistant import Trace
from agent.tools.text import fold
from evals.dataset import Expect


# Each tool's default arguments: a model that leaves `fuel` out gets "gasóleo" (simples),
# which is as right as writing it (route-03 in the first full run).
_DEFAULTS = {t.name: {k: v.get("default") for k, v in t.args.items()} for t in AGENT_TOOLS}


class Check(BaseModel):
    name: str                     # "type", "tool:get_station_info", "arg:find_cheapest_nearby.fuel", "tag:price"
    passed: bool
    detail: str = ""              # what was found instead, when it failed


def _matches(actual, expected: str | float, key: str = "") -> bool:
    """Numbers: equal. Fuels: the same fuel ("gasóleo" = "gasoleo_simples").
    Text: contained, ignoring accents and case ("Braga" in "Braga, Portugal")."""
    if actual is None:
        return False
    if key == "fuel":
        return fuel_id(str(actual)) == fuel_id(str(expected))
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        try:
            return abs(float(actual) - float(expected)) < 1e-9
        except (TypeError, ValueError):
            return False
    return fold(str(expected)) in fold(str(actual))


def check_turn(expect: Expect, answer: FinalAnswer, trace: Trace, model_text: str | None,
               ev: Evidence | None = None) -> list[Check]:
    """All the checks of one turn, in a stable order: type, tools, args, tags, doc kind, fallback.
    `ev` (the turn's Evidence) is needed only for `doc_kinds`: which document a cited passage is from."""
    checks = [Check(name="type", passed=answer.type == expect.type,
                    detail="" if answer.type == expect.type else f"got {answer.type}")]

    called = [c["name"] for c in trace.calls]
    for tool in expect.tools:
        checks.append(Check(name=f"tool:{tool}", passed=tool in called,
                            detail="" if tool in called else f"called {called or 'nothing'}"))

    for tool, args in expect.args.items():
        tool_args = [c["args"] for c in trace.calls if c["name"] == tool]
        for key, value in args.items():
            default = _DEFAULTS[tool].get(key)
            seen = [default if a.get(key) is None else a.get(key) for a in tool_args]
            ok = any(_matches(v, value, key) for v in seen)
            checks.append(Check(name=f"arg:{tool}.{key}", passed=ok,
                                detail="" if ok else f"expected {value!r}, got {seen}"))

    used = {kind for kind, _ in TAG.findall(model_text or "")}
    for kind in expect.tags:
        ok = kind in used
        checks.append(Check(name=f"tag:{kind}", passed=ok,
                            detail="" if ok else ("fallback answer" if model_text is None else f"used {sorted(used)}")))

    if expect.doc_kinds:
        cited = {int(raw) for kind, raw in TAG.findall(model_text or "") if kind == "doc" and raw.isdigit()}
        kinds = sorted({ev.docs[c].kind for c in cited if ev is not None and c in ev.docs})
        ok = any(k in expect.doc_kinds for k in kinds)
        checks.append(Check(name="doc_kind", passed=ok,
                            detail="" if ok else f"expected {expect.doc_kinds}, cited {kinds or 'nothing'}"))

    checks.append(Check(name="no_fallback", passed=not answer.used_fallback,
                        detail="" if not answer.used_fallback else "deterministic fallback was shown"))
    return checks