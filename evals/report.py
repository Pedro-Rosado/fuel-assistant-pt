"""Evaluation results (ADR-006): the data kept per run, and the Markdown report.

Pure functions on purpose: the report can be rebuilt from a saved JSON, and is
tested without running any model.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel, Field

from evals.checks import Check

RUNS_DIR = Path(__file__).with_name("runs")


class TurnResult(BaseModel):
    ask: str
    question: str                         # what was actually asked (a click becomes the full question)
    type: str | None = None
    text: str = ""                        # what the user saw
    checks: list[Check] = Field(default_factory=list)
    rung: str | None = None
    attempts: int = 0
    seconds: float = 0.0
    tool_calls: list[str] = Field(default_factory=list)
    rejections: list[list[str]] = Field(default_factory=list)
    error: str | None = None              # the runner crashed on this turn

    @property
    def passed(self) -> bool:
        return self.error is None and all(c.passed for c in self.checks)


class QuestionResult(BaseModel):
    id: str
    category: str
    turns: list[TurnResult] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.turns) and all(t.passed for t in self.turns)

    @property
    def failed_checks(self) -> list[str]:
        failed = [f"T{i}:{c.name}" for i, t in enumerate(self.turns, start=1) for c in t.checks if not c.passed]
        failed += [f"T{i}:error" for i, t in enumerate(self.turns, start=1) if t.error]
        return failed


class Run(BaseModel):
    run_id: str                           # "2026-12-09_2130"
    profile: str
    questions: list[QuestionResult] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Files
# -----------------------------------------------------------------------------
def save(run: Run, markdown: str, runs_dir: Path = RUNS_DIR) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / f"{run.run_id}.json").write_text(run.model_dump_json(indent=2), encoding="utf-8")
    path = runs_dir / f"{run.run_id}.md"
    path.write_text(markdown, encoding="utf-8")
    return path


def previous_run(run_id: str, runs_dir: Path = RUNS_DIR) -> Run | None:
    """The latest saved run before this one (file names sort by date)."""
    older = sorted(p for p in runs_dir.glob("*.json") if p.stem < run_id)
    return Run.model_validate_json(older[-1].read_text(encoding="utf-8")) if older else None


# -----------------------------------------------------------------------------
# Report
# -----------------------------------------------------------------------------
def _pct(part: int, total: int) -> str:
    return f"{100 * part / total:.0f}%" if total else "-"


def summary(run: Run) -> dict:
    """The headline numbers of a run."""
    turns = [t for q in run.questions for t in q.turns]
    answered = [t for t in turns if t.error is None]
    return {
        "questions": len(run.questions),
        "passed": sum(q.passed for q in run.questions),
        "first_try": sum(t.attempts == 1 for t in answered),
        "fallback": sum(any(c.name == "no_fallback" and not c.passed for c in t.checks) for t in answered),
        "errors": sum(t.error is not None for t in turns),
        "turns": len(turns),
        "mean_s": round(sum(t.seconds for t in answered) / len(answered), 1) if answered else 0.0,
        "max_s": max((t.seconds for t in answered), default=0.0),
    }


def compare(run: Run, before: Run | None) -> tuple[list[str], list[str]]:
    """(regressions, fixed): questions that went from pass to fail, and from fail to pass."""
    if before is None:
        return [], []
    was = {q.id: q.passed for q in before.questions}
    regressions = [q.id for q in run.questions if was.get(q.id) is True and not q.passed]
    fixed = [q.id for q in run.questions if was.get(q.id) is False and q.passed]
    return regressions, fixed


def markdown(run: Run, before: Run | None = None) -> str:
    """The report a person reads: headline, changes since the last run, categories, then every question."""
    s = summary(run)
    regressions, fixed = compare(run, before)
    lines = [
        f"# Evaluation {run.run_id} (profile: {run.profile})",
        "",
        f"**{s['passed']}/{s['questions']} questions pass ({_pct(s['passed'], s['questions'])})** · "
        f"first try {_pct(s['first_try'], s['turns'] - s['errors'])} of turns · "
        f"fallback {s['fallback']} · errors {s['errors']} · "
        f"time per turn {s['mean_s']}s mean, {s['max_s']}s max",
        "",
    ]
    if before is not None:
        lines += [f"## Since {before.run_id}", "",
                  f"- Regressions: {', '.join(regressions) or 'none'}",
                  f"- Fixed: {', '.join(fixed) or 'none'}", ""]

    by_category: dict[str, list[QuestionResult]] = defaultdict(list)
    for q in run.questions:
        by_category[q.category].append(q)
    lines += ["## By category", "", "| Category | Pass |", "|---|---|"]
    for category, items in by_category.items():
        passed = sum(q.passed for q in items)
        lines.append(f"| {category} | {passed}/{len(items)} |")

    lines += ["", "## Questions", "", "| Id | Result | Failed checks | Attempts | Seconds |", "|---|---|---|---|---|"]
    for q in run.questions:
        result = "✅" if q.passed else "❌"
        attempts = " + ".join(str(t.attempts) for t in q.turns)
        seconds = " + ".join(f"{t.seconds:.1f}" for t in q.turns)
        lines.append(f"| {q.id} | {result} | {', '.join(q.failed_checks) or ''} | {attempts} | {seconds} |")

    failed = [q for q in run.questions if not q.passed]
    if failed:
        lines += ["", "## Failures in detail", ""]
        for q in failed:
            lines.append(f"### {q.id}")
            for i, t in enumerate(q.turns, start=1):
                lines.append(f"- **T{i}** `{t.question}` → **{t.type}** (rung {t.rung or 'fallback'})")
                lines += [f"  - ❌ {c.name}: {c.detail}" for c in t.checks if not c.passed]
                if t.error:
                    lines.append(f"  - 💥 {t.error}")
                lines += [f"  - tool: `{call}`" for call in t.tool_calls]
                lines += [f"  - rejected: {r}" for r in t.rejections]
                if t.text:
                    shown = t.text.replace("\n", " ")
                    lines.append(f"  - shown: {shown[:300]}")
            lines.append("")
    return "\n".join(lines) + "\n"