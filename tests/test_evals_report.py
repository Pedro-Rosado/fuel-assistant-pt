"""Evaluation report (evals/report.py): summary, comparison with the last run, Markdown."""

from evals.checks import Check
from evals.report import QuestionResult, Run, TurnResult, compare, markdown, previous_run, save, summary


def _question(qid: str, passed: bool, attempts: int = 1, category: str = "near") -> QuestionResult:
    check = Check(name="type", passed=passed, detail="" if passed else "got refusal")
    return QuestionResult(id=qid, category=category,
                          turns=[TurnResult(ask="q", question="q", type="answer", checks=[check],
                                            attempts=attempts, seconds=2.0, tool_calls=["find_cheapest_nearby()"])])


BEFORE = Run(run_id="2026-12-08_2000", profile="production",
             questions=[_question("near-01", True), _question("near-02", False), _question("near-03", True)])
NOW = Run(run_id="2026-12-09_2000", profile="production",
          questions=[_question("near-01", False), _question("near-02", True, attempts=2),
                     _question("near-03", True)])


def test_summary_counts_passes_first_tries_and_time():
    s = summary(NOW)
    assert (s["questions"], s["passed"], s["first_try"], s["mean_s"]) == (3, 2, 2, 2.0)


def test_compare_finds_regressions_and_fixes():
    assert compare(NOW, BEFORE) == (["near-01"], ["near-02"])
    assert compare(NOW, None) == ([], [])


def test_markdown_puts_the_changes_first_and_details_failures():
    text = markdown(NOW, BEFORE)
    assert "**2/3 questions pass (67%)**" in text
    assert "- Regressions: near-01" in text and "- Fixed: near-02" in text
    assert "| near-01 | ❌ | T1:type |" in text
    assert "❌ type: got refusal" in text                      # the failure explained


def test_save_and_find_the_previous_run(tmp_path):
    save(BEFORE, markdown(BEFORE), tmp_path)
    save(NOW, markdown(NOW, BEFORE), tmp_path)
    assert previous_run(NOW.run_id, tmp_path).run_id == BEFORE.run_id
    assert previous_run(BEFORE.run_id, tmp_path) is None