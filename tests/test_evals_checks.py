"""Deterministic evaluation checks (evals/checks.py): pure, no model."""

from agent.answer import FinalAnswer
from agent.assistant import Trace
from evals.checks import check_turn
from evals.dataset import Expect


def _trace(*calls) -> Trace:
    return Trace(calls=[{"name": name, "args": args} for name, args in calls])


def _failed(checks) -> dict[str, str]:
    return {c.name: c.detail for c in checks if not c.passed}


EXPECT = Expect(type="answer", tools=["find_cheapest_nearby"],
                args={"find_cheapest_nearby": {"place": "Braga", "fuel": "gasoleo_simples"}},
                tags=["station", "price"])


def test_a_good_turn_passes_every_check():
    checks = check_turn(EXPECT, FinalAnswer(type="answer", text="..."),
                        _trace(("find_cheapest_nearby", {"place": "Braga (Braga)", "fuel": "gasoleo_simples"})),
                        "TYPE: answer\nO {station:1}, a {price:1:2101}.")
    assert _failed(checks) == {}
    assert [c.name for c in checks] == ["type", "tool:find_cheapest_nearby", "arg:find_cheapest_nearby.place",
                                        "arg:find_cheapest_nearby.fuel", "tag:station", "tag:price", "no_fallback"]


def test_each_failure_is_named_with_what_was_found():
    checks = check_turn(EXPECT, FinalAnswer(type="clarification", text="..."),
                        _trace(("find_cheapest_nearby", {"place": "Porto", "fuel": "gasolina_95"})),
                        "TYPE: clarification\nQual?")
    failed = _failed(checks)
    assert failed["type"] == "got clarification"
    assert "Porto" in failed["arg:find_cheapest_nearby.place"]
    assert set(failed) == {"type", "arg:find_cheapest_nearby.place", "arg:find_cheapest_nearby.fuel",
                           "tag:station", "tag:price"}


def test_text_args_ignore_accents_and_case_numbers_are_exact():
    expect = Expect(type="answer", tools=["find_cheapest_nearby", "check_worth_it"],
                    args={"find_cheapest_nearby": {"place": "povoa de varzim"}, "check_worth_it": {"litres": 50}})
    trace = _trace(("find_cheapest_nearby", {"place": "Póvoa de Varzim"}), ("check_worth_it", {"litres": 50.0}))
    assert _failed(check_turn(expect, FinalAnswer(type="answer", text=""), trace, "TYPE: answer\nx")) == {}
    trace = _trace(("find_cheapest_nearby", {"place": "Póvoa de Varzim"}), ("check_worth_it", {"litres": 40}))
    assert "arg:check_worth_it.litres" in _failed(check_turn(expect, FinalAnswer(type="answer", text=""), trace, "x"))


def test_fallback_fails_the_turn_and_explains_missing_tags():
    answer = FinalAnswer(type="answer", text="1. **X**: 1,9 €/l", used_fallback=True)
    failed = _failed(check_turn(EXPECT, answer, _trace(("find_cheapest_nearby", {"place": "Braga",
                                                                               "fuel": "gasoleo_simples"})), None))
    assert failed == {"tag:station": "fallback answer", "tag:price": "fallback answer",
                      "no_fallback": "deterministic fallback was shown"}


def test_an_omitted_argument_counts_as_the_tool_default():
    """route-03: the model left `fuel` out; the tool used gasoleo_simples, which is right."""
    expect = Expect(type="answer", tools=["find_cheapest_on_route"],
                    args={"find_cheapest_on_route": {"fuel": "gasoleo_simples"}})
    trace = _trace(("find_cheapest_on_route", {"origin": "Coimbra", "destination": "Lisboa"}))
    assert _failed(check_turn(expect, FinalAnswer(type="answer", text=""), trace, "TYPE: answer\nx")) == {}


def test_the_fuel_is_compared_as_a_fuel():
    """The model writes fuels freely: "gasóleo" is the expected "gasoleo_simples"."""
    trace = _trace(("find_cheapest_nearby", {"place": "Braga", "fuel": "gasóleo"}))
    assert _failed(check_turn(EXPECT, FinalAnswer(type="answer", text=""), trace,
                              "TYPE: answer\n{station:1} {price:1:2101}")) == {}


def test_a_citation_must_come_from_the_expected_document_kind():
    """ADR-005: "qual é o ISP esta semana?" must cite the weekly report, not the explainer."""
    from datetime import date

    from agent.answer import Evidence
    from agent.tools.schemas import ErseChunk, ErseSearchResult

    def chunk(cid, kind):
        return ErseChunk(chunk_id=cid, kind=kind, title="t", url="https://erse.pt/x.pdf",
                         published_on=date(2026, 12, 7), heading="h", text="x", score=0.1)

    ev = Evidence()
    ev.add(ErseSearchResult(status="ok", query="q", chunks=[chunk(1, "explainer"), chunk(2, "weekly_report")]))
    expect = Expect(type="answer", tools=["search_erse"], tags=["doc"], doc_kinds=["weekly_report"])
    trace = _trace(("search_erse", {"question": "isp"}))

    assert _failed(check_turn(expect, FinalAnswer(type="answer", text=""), trace, "TYPE: answer\nx {doc:2}.", ev)) == {}
    failed = _failed(check_turn(expect, FinalAnswer(type="answer", text=""), trace, "TYPE: answer\nx {doc:1}.", ev))
    assert failed == {"doc_kind": "expected ['weekly_report'], cited ['explainer']"}


def test_doc_kinds_without_a_doc_tag_is_a_dataset_error():
    import pytest
    with pytest.raises(ValueError, match="doc_kinds"):
        Expect(type="answer", tools=["search_erse"], doc_kinds=["weekly_report"])