"""Evaluation report (evals/report.py): summary, comparison with the last run, Markdown."""

from evals.checks import Check
from evals.judge import Grade
from evals.report import (QuestionResult, Run, TurnResult, compare, markdown, previous_run, save, save_baseline,
                          summary)


def _question(qid: str, passed: bool, attempts: int = 1, category: str = "near", model: str = "qwen",
              rejections=(), provider_errors=(), primary: str = "qwen") -> QuestionResult:
    check = Check(name="type", passed=passed, detail="" if passed else "got refusal")
    return QuestionResult(id=qid, category=category,
                          turns=[TurnResult(ask="q", question="q", type="answer", checks=[check], model=model,
                                            rung="medium", primary=primary,
                                            attempts=attempts, seconds=2.0, model_calls=2,
                                            tokens_in=7000, tokens_cached=3500, tokens_out=100,
                                            tool_calls=["find_cheapest_nearby()"],
                                            rejections=list(rejections), provider_errors=list(provider_errors))])


BEFORE = Run(run_id="2026-12-08_2000", profile="production",
             questions=[_question("near-01", True), _question("near-02", False), _question("near-03", True)])
NOW = Run(run_id="2026-12-09_2000", profile="production",
          questions=[_question("near-01", False),
                     _question("near-02", True, attempts=2, rejections=[["'1,9 €' is typed by hand"]]),
                     _question("near-03", True, attempts=2, model="nemotron",
                               provider_errors=["medium#1: APIConnectionError <- SSL"])])


def test_summary_separates_quality_from_availability():
    s = summary(NOW)
    assert (s["questions"], s["passed"], s["first_try"], s["mean_s"]) == (3, 2, 1, 2.0)
    assert (s["rejected"], s["provider_failures"]) == (1, 1)      # one of each, not "2 retries"
    assert s["chain_fallbacks"] == 1                              # near-03: answered by nemotron, not qwen
    assert s["models"] == {"qwen": 2, "nemotron": 1}
    assert (s["model_calls"], s["tokens_in"]) == (6, 21000)


def test_compare_finds_regressions_and_fixes():
    assert compare(NOW, BEFORE) == (["near-01"], ["near-02"])
    assert compare(NOW, None) == ([], [])


def test_markdown_puts_the_changes_first_and_details_failures():
    text = markdown(NOW, BEFORE)
    assert "**2/3 questions pass (67%)**" in text
    assert "- Regressions: near-01" in text and "- Fixed: near-02" in text
    assert "| near-01 | ❌ | T1:type |" in text
    assert "❌ type: got refusal" in text                      # the failure explained
    assert "21,000 tokens in (50% from the prompt cache)" in text and "3,500 tokens in per call" in text


def test_passed_questions_with_retries_are_detailed():
    text = markdown(NOW)
    retried = text.split("## Passed after retries")[1]
    assert "### near-02" in retried and "rejected: [" in retried
    assert "### near-03" in retried and "⚠️ provider: medium#1" in retried
    assert "| nemotron | 1 |" in text                         # which model answered


def test_a_baseline_is_a_named_copy_of_the_report(tmp_path):
    save(NOW, markdown(NOW), tmp_path)
    path = save_baseline(NOW, "First baseline!", runs_dir=tmp_path, baselines_dir=tmp_path / "baselines")
    assert path.name == "2026-12-09_2000_first-baseline.md"
    assert path.read_text(encoding="utf-8") == (tmp_path / "2026-12-09_2000.md").read_text(encoding="utf-8")


def test_save_and_find_the_previous_run(tmp_path):
    save(BEFORE, markdown(BEFORE), tmp_path)
    save(NOW, markdown(NOW, BEFORE), tmp_path)
    assert previous_run(NOW.run_id, tmp_path).run_id == BEFORE.run_id
    assert previous_run(BEFORE.run_id, tmp_path) is None


def test_repetitions_pass_only_if_every_run_passes_and_flaky_ones_are_named():
    run = Run(run_id="2026-12-11_1000", profile="production", repeat=3,
              questions=[_question("near-01", True), _question("near-02", True),
                         _question("near-01", True), _question("near-02", False),
                         _question("near-01", True), _question("near-02", True)])
    for i, q in enumerate(run.questions):
        q.repeat = i // 2 + 1
    s = summary(run)
    assert (s["questions"], s["passed"], s["flaky"]) == (2, 1, ["near-02"])
    text = markdown(run)
    assert "**1/2 questions pass in all 3 runs (50%)**" in text
    assert "**Flaky** (pass in some runs only): near-02" in text
    assert "| near-02 | ⚠️ 2/3 | R2:T1:type |" in text
    assert compare(run, BEFORE) == ([], [])                       # near-02 was failing, is still not fixed


def test_the_judge_section_shows_verdicts_that_do_not_count_yet():
    q = _question("near-01", True)
    q.turns[0].grades = [Grade(criterion="faithful", verdict="fail", reason="says cheapest, is second"),
                         Grade(criterion="clear_pt", verdict="pass")]
    text = markdown(Run(run_id="2026-12-11_1000", profile="production", questions=[q]))
    assert "Criteria that count toward pass/fail (calibrated): none yet" in text
    assert "| faithful | 0 | 1 | 0 | 0 | 0% |" in text
    assert "| near-01 | ✅ |  | T1:faithful |" in text           # passes: the judge does not count yet
    assert "- **T1** faithful: says cheapest, is second" in text



def test_turns_judged_by_their_own_family_are_counted():
    q = _question("near-01", True, model="openai/gpt-oss-20b")
    q.turns[0].grades = [Grade(criterion="faithful", verdict="pass")]
    q.turns[0].judge_model = "openai/gpt-oss-120b"
    assert q.turns[0].self_judged
    assert "own family (may be lenient): 1 turns" in markdown(Run(run_id="2026-12-11_1000", profile="p",
                                                                  questions=[q]))
    q.turns[0].model = "qwen/qwen3.8-27b"
    assert not q.turns[0].self_judged