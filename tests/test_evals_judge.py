"""LLM judge (evals/judge.py) and its calibration (evals/calibrate.py, evals/label.py).
Fake models only: no request leaves the machine."""

import json
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent.answer import Evidence
from agent.models import ModelSpec, Rung
from agent.tools.schemas import CheapestNearbyResult, Location, RankedStation
from evals.calibrate import LabelledTurn, cohen_kappa, criterion_stats, gated_criteria, load_labels
from evals.checks import Check
from evals.judge import evidence_summary, judge, judge_input, parse_grades
from evals.label import label_run
from evals.report import QuestionResult, Run, TurnResult
from evals.run import judge_checks

GOOD = ('{"answers_question": {"verdict": "pass", "reason": "ok"}, "faithful": {"verdict": "fail", '
        '"reason": "calls the second station the cheapest"}, "states_assumptions": {"verdict": "n/a"}, '
        '"clear_pt": {"verdict": "pass", "reason": "ok"}}')


# -----------------------------------------------------------------------------
# What the judge reads and how its reply is parsed
# -----------------------------------------------------------------------------
def test_the_reply_is_parsed_even_with_text_and_thinking_around_it():
    grades = parse_grades(f"<think>hmm</think>Here you go:\n```json\n{GOOD}\n```")
    assert [(g.criterion, g.verdict) for g in grades] == [
        ("answers_question", "pass"), ("faithful", "fail"), ("states_assumptions", "n/a"), ("clear_pt", "pass")]
    assert "second station" in grades[1].reason


@pytest.mark.parametrize("reply", ["not json", '{"faithful": {"verdict": "maybe"}}', ""])
def test_a_bad_reply_is_an_error_not_a_verdict(reply):
    assert {g.verdict for g in parse_grades(reply)} == {"error"}


def test_the_data_is_compact():
    where = Location(label="Matosinhos (Porto)", lat=41.18, lon=-8.69, source="gazetteer")
    when = datetime(2026, 12, 10, 8, 30, tzinfo=timezone.utc)
    station = RankedStation(station_id=1, fuel_id=2101, price_eur=Decimal("1.919"), dgeg_updated_at=when,
                            station_name="Posto 1", brand="GALP", municipality="Matosinhos", lat=41.18, lon=-8.69,
                            rank=1, distance_km=1.2, distance_kind="straight_line")
    ev = Evidence()
    ev.add(CheapestNearbyResult(location=where, fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                radius_km=5, source="dgeg_live", fetched_at=when, n_stations=1,
                                average_price_eur=None, results=[station], nearest=station))
    data = evidence_summary(ev)
    assert data.startswith("CheapestNearbyResult: ")
    assert "Gasóleo simples" in data and '"1.919"' in data
    assert '"lat"' not in data and "attribution" not in data            # noise removed
    assert evidence_summary(Evidence()) == "(no tool was called)"


def test_the_judge_sees_the_conversation_and_the_note():
    text = judge_input([("gasóleo em Braga", "O mais barato é o X.")], "e compensa?", "Não compensa.",
                       "WorthItResult: {}", note="mentions services")
    assert "User: gasóleo em Braga" in text and "# Answer the user saw\nNão compensa." in text
    assert text.endswith("mentions services")


# -----------------------------------------------------------------------------
# The call: the judge chain
# -----------------------------------------------------------------------------
class Fake(GenericFakeChatModel):
    pass


class Down(GenericFakeChatModel):
    def _generate(self, *args, **kwargs):
        raise RuntimeError("429 quota exceeded")


def _rung(*models) -> Rung:
    return Rung(name="judge", specs=[ModelSpec("fake", f"judge-{i}") for i in range(len(models))],
                models=list(models))


def test_the_next_judge_answers_when_the_first_is_down_or_talks_nonsense():
    rung = _rung(Down(messages=iter([])), Fake(messages=iter([AIMessage("no idea")])),
                 Fake(messages=iter([AIMessage(GOOD)])))
    grades, model = judge(rung, "...")
    assert model == "judge-2" and grades[1].verdict == "fail"


def test_no_judge_available_gives_errors():
    grades, model = judge(_rung(Down(messages=iter([]))), "...")
    assert model is None and {g.verdict for g in grades} == {"error"}
    assert "429" in grades[0].reason


def test_only_calibrated_criteria_become_checks():
    grades = parse_grades(GOOD)
    assert judge_checks(grades, []) == []
    (check,) = judge_checks(grades, ["faithful"])
    assert check == Check(name="judge:faithful", passed=False, detail="calls the second station the cheapest")
    assert all(c.passed for c in judge_checks(grades, ["states_assumptions", "clear_pt"]))   # n/a passes


# -----------------------------------------------------------------------------
# Calibration
# -----------------------------------------------------------------------------
def test_kappa_discounts_chance_agreement():
    assert cohen_kappa(["pass", "fail"] * 10, ["pass", "fail"] * 10) == 1.0
    # 90% agreement, but the judge always says pass: no better than chance
    assert cohen_kappa(["pass"] * 9 + ["fail"], ["pass"] * 10) == 0.0
    assert cohen_kappa(["pass"] * 5, ["pass"] * 5) is None          # one verdict only: undefined
    assert cohen_kappa([], []) is None


def _item(i: int, human: str, judge_verdict: str) -> LabelledTurn:
    verdicts = {"answers_question": human, "faithful": "pass", "states_assumptions": "n/a", "clear_pt": "pass"}
    return LabelledTurn(id=f"q{i}", turn=1, question="?", answer="!", human=verdicts,
                        judge={**verdicts, "answers_question": judge_verdict})


def test_a_criterion_counts_only_with_enough_labels_and_agreement():
    agree = [_item(i, v, v) for i, v in enumerate(["pass", "fail"] * 15)]       # 30, perfect
    stats = criterion_stats(agree, "answers_question")
    assert (stats.n, stats.kappa, stats.trusted) == (30, 1.0, True)
    assert not criterion_stats(agree[:20], "answers_question").trusted           # too few
    noisy = agree[:24] + [_item(i, "fail", "pass") for i in range(6)]
    stats = criterion_stats(noisy, "answers_question")
    assert not stats.trusted and stats.confusion["fail->pass"] == 6


def test_a_calibration_counts_only_for_its_own_judge(tmp_path):
    assert gated_criteria("judge-a", tmp_path / "missing.json") == []          # never calibrated
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"judge_model": "judge-a", "criteria": {
        "faithful": {"trusted": True}, "clear_pt": {"trusted": False}}}), encoding="utf-8")
    assert gated_criteria("judge-a", path) == ["faithful"]
    assert gated_criteria("judge-b", path) == []                                # the judge changed


def test_labelling_is_blind_saved_after_each_turn_and_resumable(tmp_path):
    turns = [TurnResult(ask=f"q{i}", question=f"q{i}", text="resposta", data="DATA",
                        grades=parse_grades(GOOD), judge_model="judge-0") for i in (1, 2)]
    run = Run(run_id="2026-12-11_0930", profile="production",
              questions=[QuestionResult(id="near-01", category="near", turns=turns)])
    shown: list[str] = []

    answers = iter(["p", "x", "f", "n", "p",      # turn 1 ("x" is ignored and asked again)
                    "q"])                         # stop during turn 2
    assert label_run(run, tmp_path, read=lambda _: next(answers), show=shown.append) == 1
    assert not any("calls the second station" in s for s in shown)          # the judge's opinion never shows
    (item,) = load_labels(tmp_path)
    assert item.human == {"answers_question": "pass", "faithful": "fail", "states_assumptions": "n/a",
                          "clear_pt": "pass"}
    assert item.judge["faithful"] == "fail"

    answers = iter(["p", "p", "n", "p"])          # again: only turn 2 is left
    assert label_run(run, tmp_path, read=lambda _: next(answers), show=shown.append) == 1
    assert [i.turn for i in load_labels(tmp_path)] == [1, 2]