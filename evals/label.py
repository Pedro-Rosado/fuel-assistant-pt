"""Label the judged turns of a run by hand, blind to the judge (ADR-006).

    python -m evals.label 2026-12-11_0930           # every judged turn of that run
    python -m evals.label 2026-12-11_0930 --limit 10

For each turn you see the conversation, the answer the user saw and the data the
tools returned, exactly what the judge saw, but NOT the judge's verdicts (seeing
them first would pull your answer toward them). Answer each criterion with
p (pass), f (fail) or n (n/a). Progress is saved after every turn; run the command
again to continue where you stopped, or type q to stop.

Then: python -m evals.calibrate
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

import yaml

from evals.calibrate import LABELS_DIR, LabelledTurn, labels_path
from evals.dataset import CRITERIA
from evals.report import RUNS_DIR, Run, load_run

# What each criterion asks, in a line (the judge reads the long version in evals/judge.py)
QUESTIONS = {
    "answers_question": "Faz o que o utilizador precisava (combustível, sítio, tipo de pergunta)?",
    "faithful": "O texto à volta dos factos bate certo com os dados (mais barato, compensa, aberto)?",
    "states_assumptions": "Diz o que assumiu (variante do combustível, litros, consumo)? n se nada foi assumido",
    "clear_pt": "Português europeu, por 'tu', curto, sem jargão interno?",
}
_KEYS = {"p": "pass", "f": "fail", "n": "n/a"}


class Stop(Exception):
    """The user typed q."""


def _ask(criterion: str, read: Callable[[str], str]) -> str:
    while True:
        key = read(f"  {criterion} - {QUESTIONS[criterion]} [p/f/n, q=sair] ").strip().lower()
        if key == "q":
            raise Stop
        if key in _KEYS:
            return _KEYS[key]


def pending_turns(run: Run, done: set[tuple[str, int, int]]):
    """(question, turn number, earlier turns) for every judged turn not labelled yet."""
    for q in run.questions:
        for i, t in enumerate(q.turns, start=1):
            if t.grades and all(g.verdict != "error" for g in t.grades) and (q.id, q.repeat, i) not in done:
                yield q, i, q.turns[: i - 1]


def label_run(run: Run, labels_dir: Path = LABELS_DIR, limit: int | None = None,
              read: Callable[[str], str] = input, show: Callable[[str], None] = print) -> int:
    """Label up to `limit` turns; returns how many were labelled now."""
    path = labels_path(run.run_id, labels_dir)
    saved = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    items = [LabelledTurn.model_validate(i) for i in (saved or {}).get("items", [])]
    done = {(i.id, i.repeat, i.turn) for i in items}
    todo = list(pending_turns(run, done))[:limit]

    labelled = 0
    for n, (q, i, earlier) in enumerate(todo, start=1):
        t = q.turns[i - 1]
        show(f"\n{'=' * 80}\n[{n}/{len(todo)}] {q.id} (run {q.repeat}) turn {i}")
        for e in earlier:
            show(f"  utilizador: {e.question}\n  assistente: {e.text}")
        show(f"\nUTILIZADOR: {t.question}\n\nRESPOSTA:\n{t.text}\n\nDADOS DAS FERRAMENTAS:\n{t.data}\n")
        try:
            human = {c: _ask(c, read) for c in CRITERIA}
        except Stop:
            break
        items.append(LabelledTurn(id=q.id, repeat=q.repeat, turn=i, question=t.question, answer=t.text,
                                  human=human, judge={g.criterion: g.verdict for g in t.grades},
                                  judge_model=t.judge_model))
        labels_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump({"run_id": run.run_id, "items": [x.model_dump() for x in items]},
                                       allow_unicode=True, sort_keys=False), encoding="utf-8")
        labelled += 1
    return labelled


def main() -> None:
    parser = argparse.ArgumentParser(description="Label judged turns by hand, blind to the judge.")
    parser.add_argument("run_id", help="e.g. 2026-12-11_0930 (a file in evals/runs/)")
    parser.add_argument("--limit", type=int, help="label at most this many turns now")
    args = parser.parse_args()
    run = load_run(args.run_id, RUNS_DIR)
    n = label_run(run, limit=args.limit)
    print(f"\n{n} turns labelled -> {labels_path(run.run_id)}. Next: python -m evals.calibrate")


if __name__ == "__main__":
    main()