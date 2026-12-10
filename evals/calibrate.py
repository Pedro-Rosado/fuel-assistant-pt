"""Calibrate the LLM judge against human labels (ADR-006).

    python -m evals.label 2026-12-11_0930      # label the judged turns of a run (blind)
    python -m evals.calibrate                  # agreement per criterion -> evals/calibration.json

A judge criterion COUNTS toward pass/fail only once it agrees with a human:
at least MIN_LABELS labelled turns and Cohen's kappa >= KAPPA_MIN. Kappa, not raw
agreement: when 90% of answers pass, a judge that always says "pass" agrees 90% of
the time and is useless; kappa discounts the agreement expected by chance.

Labels live in evals/labels/<run_id>.yaml (committed): each item keeps the question,
the answer, the human verdicts and the judge verdicts, so calibration can be redone
without the run files (which are local).

A calibration belongs to ONE judge model: only labels judged by the current judge
(models.yaml) are used, and its criteria stop counting as soon as the judge changes.
The human verdicts stay valid for the next judge: only the judge's side must be redone.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel

from agent.models import load_ladder
from evals.dataset import CRITERIA

LABELS_DIR = Path(__file__).with_name("labels")
CALIBRATION_FILE = Path(__file__).with_name("calibration.json")
MIN_LABELS = 30          # fewer, and one disagreement moves kappa too much
KAPPA_MIN = 0.8          # "almost perfect" agreement (Landis & Koch)
VERDICTS = ("pass", "fail", "n/a")


class LabelledTurn(BaseModel):
    id: str
    repeat: int = 1
    turn: int
    question: str
    answer: str
    human: dict[str, str]                 # criterion -> pass | fail | n/a
    judge: dict[str, str]
    judge_model: str | None = None


class CriterionStats(BaseModel):
    n: int                                # turns where both a human and the judge gave a verdict
    agreement: float | None
    kappa: float | None                   # None when undefined (only one verdict ever used)
    confusion: dict[str, int]             # "human->judge": count, e.g. "fail->pass": 2
    trusted: bool


# -----------------------------------------------------------------------------
# Pure
# -----------------------------------------------------------------------------
def cohen_kappa(human: list[str], judge: list[str]) -> float | None:
    """Agreement beyond chance: 1 = perfect, 0 = what chance alone gives.
    po = observed agreement; pe = sum over verdicts of P(human=v) * P(judge=v)."""
    n = len(human)
    if n == 0:
        return None
    observed = sum(h == j for h, j in zip(human, judge)) / n
    h_counts, j_counts = Counter(human), Counter(judge)
    expected = sum(h_counts[v] * j_counts[v] for v in VERDICTS) / (n * n)
    if expected == 1:                     # both always gave the same single verdict: undefined
        return None
    return round((observed - expected) / (1 - expected), 3)


def criterion_stats(items: list[LabelledTurn], criterion: str) -> CriterionStats:
    pairs = [(t.human[criterion], t.judge[criterion]) for t in items
             if t.human.get(criterion) in VERDICTS and t.judge.get(criterion) in VERDICTS]
    human, judge = [h for h, _ in pairs], [j for _, j in pairs]
    kappa = cohen_kappa(human, judge)
    agreement = round(sum(h == j for h, j in pairs) / len(pairs), 3) if pairs else None
    return CriterionStats(
        n=len(pairs), agreement=agreement, kappa=kappa,
        confusion=dict(Counter(f"{h}->{j}" for h, j in pairs)),
        trusted=len(pairs) >= MIN_LABELS and kappa is not None and kappa >= KAPPA_MIN)


# -----------------------------------------------------------------------------
# Files
# -----------------------------------------------------------------------------
def labels_path(run_id: str, labels_dir: Path = LABELS_DIR) -> Path:
    return labels_dir / f"{run_id}.yaml"


def load_labels(labels_dir: Path = LABELS_DIR) -> list[LabelledTurn]:
    items: list[LabelledTurn] = []
    for path in sorted(labels_dir.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        items += [LabelledTurn.model_validate(item) for item in raw.get("items", [])]
    return items


def gated_criteria(judge_model: str, path: Path = CALIBRATION_FILE) -> list[str]:
    """The criteria that count toward pass/fail for this judge model; none before the
    first calibration, and none if the calibration was made for another judge."""
    if not path.exists():
        return []
    calibration = json.loads(path.read_text(encoding="utf-8"))
    if calibration.get("judge_model") != judge_model:
        return []
    return [c for c in CRITERIA if calibration["criteria"].get(c, {}).get("trusted")]


def main() -> None:
    judge_model = load_ladder("judge")[0].specs[0].model
    every = load_labels()
    items = [t for t in every if t.judge_model == judge_model]
    stats = {c: criterion_stats(items, c) for c in CRITERIA}
    CALIBRATION_FILE.write_text(json.dumps(
        {"date": date.today().isoformat(), "judge_model": judge_model, "labelled_turns": len(items),
         "min_labels": MIN_LABELS, "kappa_min": KAPPA_MIN,
         "criteria": {c: s.model_dump() for c, s in stats.items()}},
        indent=2), encoding="utf-8")

    print(f"Judge {judge_model}: {len(items)} labelled turns ({len(every) - len(items)} judged by other models, "
          f"not used). A criterion counts when n >= {MIN_LABELS} and kappa >= {KAPPA_MIN}.\n")
    print(f"{'criterion':20} {'n':>4} {'agree':>6} {'kappa':>6}  counts?  disagreements (human->judge)")
    for criterion, s in stats.items():
        agree = f"{s.agreement:.0%}" if s.agreement is not None else "-"
        kappa = f"{s.kappa:.2f}" if s.kappa is not None else "-"
        wrong = ", ".join(f"{k}: {v}" for k, v in s.confusion.items() if k.split("->")[0] != k.split("->")[1])
        print(f"{criterion:20} {s.n:>4} {agree:>6} {kappa:>6}  {'YES' if s.trusted else 'no ':7}  {wrong or '-'}")
    print(f"\nSaved {CALIBRATION_FILE.name}: commit it with the labels.")


if __name__ == "__main__":
    main()