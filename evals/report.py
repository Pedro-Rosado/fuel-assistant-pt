"""Evaluation results (ADR-006): the data kept per run, and the Markdown report.

Pure functions on purpose: the report can be rebuilt from a saved JSON, and is
tested without running any model.

Repetitions (--repeat N): the same question runs N times. A question PASSES only if
it passes every time; one that passes sometimes is FLAKY, the most useful thing a
repeated run can show (free models are not deterministic, even at low temperature).
"""

from __future__ import annotations

import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from pydantic import BaseModel, Field

from agent.models import family
from evals.checks import Check
from evals.dataset import CRITERIA
from evals.judge import Grade

RUNS_DIR = Path(__file__).with_name("runs")                 # local working area (gitignored)
BASELINES_DIR = Path(__file__).with_name("baselines")       # milestones, committed


class TurnResult(BaseModel):
    ask: str
    question: str                         # what was actually asked (a click becomes the full question)
    type: str | None = None
    text: str = ""                        # what the user saw
    checks: list[Check] = Field(default_factory=list)
    rung: str | None = None
    model: str | None = None              # the model that wrote the answer (None = fallback)
    primary: str | None = None            # the rung's first model; a different `model` = chain fallback
    attempts: int = 0
    seconds: float = 0.0
    model_calls: int = 0                  # model responses over all attempts
    tokens_in: int = 0                    # as reported by the providers
    tokens_cached: int = 0                # part of tokens_in from the prompt cache (free of rate limits on Groq)
    tokens_out: int = 0
    tool_calls: list[str] = Field(default_factory=list)
    rejections: list[list[str]] = Field(default_factory=list)   # QUALITY: the validator said no
    provider_errors: list[str] = Field(default_factory=list)     # AVAILABILITY: a whole rung failed
    error: str | None = None              # the runner crashed on this turn
    data: str = ""                        # the tool results, as the judge (and a human labeller) read them
    grades: list[Grade] = Field(default_factory=list)            # LLM judge; empty = not judged
    judge_model: str | None = None

    @property
    def passed(self) -> bool:
        return self.error is None and all(c.passed for c in self.checks)

    @property
    def model_label(self) -> str:
        """The model's name; 'fallback' when no model answered; the rung when the provider did not say."""
        if self.rung is None:
            return "fallback"
        return self.model or f"{self.rung} (model not reported)"

    @property
    def chain_fallback(self) -> bool:
        """Answered, but not by the rung's first model: that provider failed (quota, timeout) and
        the chain moved on silently. No retry is counted, but it costs time."""
        return bool(self.model and self.primary and self.model != self.primary)

    @property
    def retried(self) -> bool:
        return bool(self.rejections or self.provider_errors)

    @property
    def judge_fails(self) -> list[str]:
        return [g.criterion for g in self.grades if g.verdict == "fail"]

    @property
    def self_judged(self) -> bool:
        """Judged by a model of the family that wrote the answer: its verdicts may be lenient."""
        return bool(self.judge_model and family(self.judge_model) == family(self.model))


class QuestionResult(BaseModel):
    id: str
    category: str
    repeat: int = 1                       # which repetition (1..N)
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
    repeat: int = 1                       # N in --repeat N
    gated: list[str] = Field(default_factory=list)   # judge criteria that count toward pass/fail (calibrated)
    questions: list[QuestionResult] = Field(default_factory=list)   # N entries per question id


# -----------------------------------------------------------------------------
# Files
# -----------------------------------------------------------------------------
def save(run: Run, markdown: str, runs_dir: Path = RUNS_DIR) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / f"{run.run_id}.json").write_text(run.model_dump_json(indent=2), encoding="utf-8")
    path = runs_dir / f"{run.run_id}.md"
    path.write_text(markdown, encoding="utf-8")
    return path


def save_baseline(run: Run, description: str, runs_dir: Path = RUNS_DIR,
                  baselines_dir: Path = BASELINES_DIR) -> Path:
    """Copy a run's report to evals/baselines/ as a milestone: '2026-12-10_1005_first-baseline.md'."""
    slug = re.sub(r"[^a-z0-9]+", "-", description.lower()).strip("-") or "baseline"
    baselines_dir.mkdir(parents=True, exist_ok=True)
    target = baselines_dir / f"{run.run_id}_{slug}.md"
    shutil.copyfile(runs_dir / f"{run.run_id}.md", target)
    return target


def load_run(run_id: str, runs_dir: Path = RUNS_DIR) -> Run:
    return Run.model_validate_json((runs_dir / f"{run_id}.json").read_text(encoding="utf-8"))


def previous_run(run_id: str, runs_dir: Path = RUNS_DIR) -> Run | None:
    """The latest saved run before this one (file names sort by date)."""
    older = sorted(p for p in runs_dir.glob("*.json") if p.stem < run_id)
    return Run.model_validate_json(older[-1].read_text(encoding="utf-8")) if older else None


# -----------------------------------------------------------------------------
# Report
# -----------------------------------------------------------------------------
def _pct(part: int, total: int) -> str:
    return f"{100 * part / total:.0f}%" if total else "-"


def _per(total: int, count: int) -> str:
    return f"{total / count:,.0f}" if count else "-"


def by_id(run: Run) -> dict[str, list[QuestionResult]]:
    """The repetitions of each question, in file order."""
    groups: dict[str, list[QuestionResult]] = defaultdict(list)
    for q in run.questions:
        groups[q.id].append(q)
    return groups


def _passes(reps: list[QuestionResult]) -> int:
    return sum(q.passed for q in reps)


def summary(run: Run) -> dict:
    """The headline numbers of a run. Questions count once, whatever N is; turns count every repetition."""
    groups = by_id(run)
    turns = [t for q in run.questions for t in q.turns]
    answered = [t for t in turns if t.error is None]
    graded = [g for t in answered for g in t.grades]
    return {
        "questions": len(groups),
        "passed": sum(_passes(reps) == len(reps) for reps in groups.values()),     # every repetition
        "flaky": sorted(i for i, reps in groups.items() if 0 < _passes(reps) < len(reps)),
        "turns": len(turns),
        "first_try": sum(t.attempts == 1 for t in answered),
        "rejected": sum(bool(t.rejections) for t in answered),             # quality
        "provider_failures": sum(bool(t.provider_errors) for t in answered),  # availability: rung down
        "chain_fallbacks": sum(t.chain_fallback for t in answered),          # availability: first model down
        "fallback": sum(any(c.name == "no_fallback" and not c.passed for c in t.checks) for t in answered),
        "errors": sum(t.error is not None for t in turns),
        "models": Counter(t.model_label for t in answered),
        "model_calls": sum(t.model_calls for t in answered),
        "tokens_in": sum(t.tokens_in for t in answered),
        "tokens_cached": sum(t.tokens_cached for t in answered),
        "tokens_out": sum(t.tokens_out for t in answered),
        "mean_s": round(sum(t.seconds for t in answered) / len(answered), 1) if answered else 0.0,
        "max_s": max((t.seconds for t in answered), default=0.0),
        "judge": {c: Counter(g.verdict for g in graded if g.criterion == c) for c in CRITERIA},
        "judged_turns": sum(bool(t.grades) for t in answered),
        "self_judged": sum(t.self_judged for t in answered),
    }


def compare(run: Run, before: Run | None) -> tuple[list[str], list[str]]:
    """(regressions, fixed): questions that went from pass to fail, and from fail to pass.
    With repetitions, a question passes only if every repetition passed."""
    if before is None:
        return [], []
    was = {i: _passes(reps) == len(reps) for i, reps in by_id(before).items()}
    now = {i: _passes(reps) == len(reps) for i, reps in by_id(run).items()}
    regressions = [i for i, ok in now.items() if was.get(i) is True and not ok]
    fixed = [i for i, ok in now.items() if was.get(i) is False and ok]
    return regressions, fixed


def _result_cell(reps: list[QuestionResult]) -> str:
    k, n = _passes(reps), len(reps)
    mark = "✅" if k == n else ("❌" if k == 0 else "⚠️")
    return mark if n == 1 else f"{mark} {k}/{n}"


def _cell(reps: list[QuestionResult], fmt) -> str:
    """One value per turn joined by ' + ', one group per repetition joined by ' · '."""
    return " · ".join(" + ".join(fmt(t) for t in q.turns) for q in reps)


def _prefixed(q: QuestionResult, items: list[str], repeated: bool) -> list[str]:
    return [f"R{q.repeat}:{x}" for x in items] if repeated else items


def markdown(run: Run, before: Run | None = None) -> str:
    """The report a person reads: headline, changes since the last run, categories, judge, then every question."""
    s = summary(run)
    regressions, fixed = compare(run, before)
    repeated = run.repeat > 1
    every = f" in all {run.repeat} runs" if repeated else ""
    lines = [
        f"# Evaluation {run.run_id} (profile: {run.profile}{f', repeat {run.repeat}' if repeated else ''})",
        "",
        f"**{s['passed']}/{s['questions']} questions pass{every} ({_pct(s['passed'], s['questions'])})** · "
        f"first try {_pct(s['first_try'], s['turns'] - s['errors'])} of turns · "
        f"time per turn {s['mean_s']}s mean, {s['max_s']}s max",
        "",
        "| Quality: rejected by the validator | Availability: first model down | Availability: rung down "
        "| Fallback answers | Crashes |",
        "|---|---|---|---|---|",
        f"| {s['rejected']} turns | {s['chain_fallbacks']} turns | {s['provider_failures']} turns "
        f"| {s['fallback']} | {s['errors']} |",
        "",
        f"**Cost:** {s['model_calls']} model calls · {s['tokens_in']:,} tokens in "
        f"({_pct(s['tokens_cached'], s['tokens_in'])} from the prompt cache), {s['tokens_out']:,} out · "
        f"{_per(s['tokens_in'], s['model_calls'])} tokens in per call · "
        f"{_per(s['tokens_in'], s['turns'] - s['errors'])} per turn",
        "",
    ]
    if repeated:
        lines += [f"**Flaky** (pass in some runs only): {', '.join(s['flaky']) or 'none'}", ""]
    if before is not None:
        lines += [f"## Since {before.run_id}", "",
                  f"- Regressions: {', '.join(regressions) or 'none'}",
                  f"- Fixed: {', '.join(fixed) or 'none'}", ""]

    groups = by_id(run)
    by_category: dict[str, list[list[QuestionResult]]] = defaultdict(list)
    for reps in groups.values():
        by_category[reps[0].category].append(reps)
    lines += ["## By category", "", "| Category | Pass |", "|---|---|"]
    for category, items in by_category.items():
        passed = sum(_passes(reps) == len(reps) for reps in items)
        lines.append(f"| {category} | {passed}/{len(items)} |")

    if s["judged_turns"]:
        lines += ["", "## LLM judge", "",
                  f"{s['judged_turns']} turns judged. Criteria that count toward pass/fail (calibrated): "
                  f"{', '.join(run.gated) or 'none yet'}; the others are information only. "
                  f"Judged by the answering model's own family (may be lenient): {s['self_judged']} turns.", "",
                  "| Criterion | Pass | Fail | n/a | Judge error | Pass rate |", "|---|---|---|---|---|---|"]
        for criterion, counts in s["judge"].items():
            rate = _pct(counts["pass"], counts["pass"] + counts["fail"])
            lines.append(f"| {criterion} | {counts['pass']} | {counts['fail']} | {counts['n/a']} "
                         f"| {counts['error']} | {rate} |")

    lines += ["", "## Models that answered", "", "| Model | Turns |", "|---|---|"]
    lines += [f"| {model} | {n} |" for model, n in s["models"].most_common()]

    lines += ["", "## Questions", "",
              "| Id | Result | Failed checks | Judge fails | Attempts | Seconds | Tokens in | Model |",
              "|---|---|---|---|---|---|---|---|"]
    for qid, reps in groups.items():
        failed = [x for q in reps for x in _prefixed(q, q.failed_checks, repeated)]
        judged = [x for q in reps for x in _prefixed(
            q, [f"T{i}:{c}" for i, t in enumerate(q.turns, start=1) for c in t.judge_fails], repeated)]
        lines.append(f"| {qid} | {_result_cell(reps)} | {', '.join(failed)} | {', '.join(judged)} "
                     f"| {_cell(reps, lambda t: str(t.attempts))} | {_cell(reps, lambda t: f'{t.seconds:.1f}')} "
                     f"| {_cell(reps, lambda t: f'{t.tokens_in:,}')} | {_cell(reps, lambda t: t.model_label)} |")

    failed_reps = [q for q in run.questions if not q.passed]
    if failed_reps:
        lines += ["", "## Failures in detail", ""]
        for q in failed_reps:
            lines += _detail(q, repeated)

    # Passed, but not at the first attempt: right for the user, costly in quota and time
    retried = [q for q in run.questions if q.passed and any(t.retried for t in q.turns)]
    if retried:
        lines += ["", "## Passed after retries", ""]
        for q in retried:
            lines += _detail(q, repeated)

    # What the judge did not like, in passed questions too (until calibrated it does not fail them)
    judged = [q for q in run.questions if any(t.judge_fails for t in q.turns)]
    if judged:
        lines += ["", "## Judge fails in detail", ""]
        for q in judged:
            lines.append(f"### {q.id}{f' (run {q.repeat})' if repeated else ''}")
            for i, t in enumerate(q.turns, start=1):
                lines += [f"- **T{i}** {g.criterion}: {g.reason}" for g in t.grades if g.verdict == "fail"]
                if t.judge_fails:
                    lines.append(f"  - shown: {t.text.replace(chr(10), ' ')[:300]}")
            lines.append("")
    return "\n".join(lines) + "\n"


def _detail(q: QuestionResult, repeated: bool = False) -> list[str]:
    """Everything needed to understand one question without running it again."""
    lines = [f"### {q.id}{f' (run {q.repeat})' if repeated else ''}"]
    for i, t in enumerate(q.turns, start=1):
        lines.append(f"- **T{i}** `{t.question}` → **{t.type}** "
                     f"(model {t.model_label}, {t.attempts} attempts)")
        lines += [f"  - ❌ {c.name}: {c.detail}" for c in t.checks if not c.passed]
        if t.error:
            lines.append(f"  - 💥 {t.error}")
        lines += [f"  - ⚠️ provider: {e}" for e in t.provider_errors]
        lines += [f"  - tool: `{call}`" for call in t.tool_calls]
        lines += [f"  - rejected: {r}" for r in t.rejections]
        if t.text:
            shown = t.text.replace("\n", " ")
            lines.append(f"  - shown: {shown[:300]}")
    lines.append("")
    return lines