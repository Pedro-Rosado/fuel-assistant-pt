"""Run the evaluation questions against the real assistant (ADR-006).

    python -m evals.run                      # all 30 questions, judged (15-25 min: free-tier quotas)
    python -m evals.run --only near worth    # questions whose id starts with these
    python -m evals.run --pause 20           # more seconds between questions (tokens per minute)
    python -m evals.run --repeat 3           # every question 3 times: finds the flaky ones
    python -m evals.run --no-judge           # deterministic checks only (saves the judge's quota)
    python -m evals.run --repeat 3 --baseline "first baseline"   # a milestone, copied to evals/baselines/

Every question is a conversation (agent/conversation.py), one turn after another,
exactly as a user would have it. Each turn gets the deterministic checks and, unless
--no-judge, the LLM judge; judge criteria count toward pass/fail only once calibrated
(evals/calibrate.py). The report goes to evals/runs/<date_time>.md, compared with the
previous run; the details go to the .json next to it.
"""

from __future__ import annotations

import argparse
import logging
import os
import time
from datetime import datetime

import psycopg

from agent import config
from agent.agent_tools import AgentContext
from agent.conversation import converse
from agent.errors import describe
from agent.models import Rung, load_ladder
from evals.calibrate import gated_criteria
from evals.checks import Check, check_turn
from evals.dataset import Question, load_questions
from evals.judge import Grade, evidence_summary, judge, judge_input
from evals.report import QuestionResult, Run, TurnResult, markdown, previous_run, save, save_baseline
from ingestion.config import LOCAL_TZ

log = logging.getLogger("evals")


def judge_checks(grades: list[Grade], gated: list[str]) -> list[Check]:
    """Calibrated criteria become ordinary checks: a 'fail' fails the turn. 'n/a' passes;
    a judge error does not fail the turn (an unavailable judge says nothing about the answer)."""
    return [Check(name=f"judge:{g.criterion}", passed=g.verdict != "fail",
                  detail=g.reason if g.verdict == "fail" else "")
            for g in grades if g.criterion in gated]


def load_judge() -> Rung | None:
    """The judge, or None with a warning: a missing key or an unknown profile must not
    stop the deterministic checks."""
    try:
        return load_ladder("judge")[0]
    except (RuntimeError, ValueError, KeyError) as exc:
        print(f"WARNING: no LLM judge ({exc}); running the deterministic checks only")
        return None


def run_question(question: Question, conn: psycopg.Connection, ladder: list[Rung], run_id: str, *,
                 repeat: int = 1, judge_rung: Rung | None = None, gated: list[str] | None = None) -> QuestionResult:
    """All turns of one question, in one conversation. A crash fails that turn, not the run."""
    result = QuestionResult(id=question.id, category=question.category, repeat=repeat)
    conversation_id = f"eval-{run_id}-{question.id}-{repeat}"
    for turn in question.turns:
        ctx = AgentContext(conn=conn, shared_location=question.location)     # one per turn, like a request
        try:
            reply = converse(turn.ask, conn, conversation_id, ladder=ladder, context=ctx,
                             use_cache=False)        # measure the models, not the cache
        except Exception as exc:  # noqa: BLE001 - record it and go on with the next question
            log.exception("%s crashed", question.id)
            result.turns.append(TurnResult(ask=turn.ask, question=turn.ask, error=describe(exc)))
            break                                   # later turns depend on this one
        trace = reply.trace
        data = evidence_summary(ctx.evidence)
        grades, judge_model = [], None
        if judge_rung is not None and not reply.answer.used_fallback:   # the fallback is not the model's text
            history = [(t.question, t.text) for t in result.turns]
            grades, judge_model = judge(judge_rung, judge_input(history, reply.question, reply.answer.text,
                                                                data, question.judge_note))
        result.turns.append(TurnResult(
            ask=turn.ask, question=reply.question, type=reply.answer.type, text=reply.answer.text,
            checks=check_turn(turn.expect, reply.answer, trace, reply.model_text, ctx.evidence) + judge_checks(grades, gated or []),
            rung=trace.rung, model=trace.model, primary=trace.primary, attempts=trace.attempts,
            seconds=trace.seconds, model_calls=trace.model_calls, tokens_in=trace.tokens_in,
            tokens_cached=trace.tokens_cached, tokens_out=trace.tokens_out,
            tool_calls=trace.tool_calls, rejections=trace.rejections, provider_errors=trace.errors,
            data=data, grades=grades, judge_model=judge_model))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the assistant on evals/questions.yaml.")
    parser.add_argument("--only", nargs="*", help="id prefixes, e.g. near worth-01")
    parser.add_argument("--pause", type=float, default=5.0, help="seconds between questions (default 5)")
    parser.add_argument("--repeat", type=int, default=1, help="run every question N times (default 1)")
    parser.add_argument("--no-judge", action="store_true", help="skip the LLM judge")
    parser.add_argument("--baseline", metavar="DESCRIPTION",
                        help="also keep the report as a milestone in evals/baselines/ (full runs only)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    if args.baseline and args.only:
        parser.error("--baseline needs every question: remove --only")   # a partial run is no milestone
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")

    questions = load_questions(only=args.only)
    profile = os.getenv("MODEL_PROFILE", "production")
    ladder = load_ladder(profile)                                     # built once for the whole run
    judge_rung = None if args.no_judge else load_judge()
    gated = gated_criteria(judge_rung.specs[0].model) if judge_rung else []
    run = Run(run_id=datetime.now(LOCAL_TZ).strftime("%Y-%m-%d_%H%M"), profile=profile,
              repeat=args.repeat, gated=gated)
    total = len(questions) * args.repeat
    print(f"Run {run.run_id}: {len(questions)} questions x {args.repeat}, profile {profile}, "
          f"judge {'off' if judge_rung is None else ' -> '.join(s.label for s in judge_rung.specs)}, "
          f"judge criteria that count: {', '.join(gated) or 'none (not calibrated)'}")

    with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
        try:
            done = 0
            for repeat in range(1, args.repeat + 1):           # whole passes: repetitions far apart in time
                for question in questions:
                    result = run_question(question, conn, ladder, run.run_id, repeat=repeat,
                                          judge_rung=judge_rung, gated=gated)
                    run.questions.append(result)
                    done += 1
                    mark = "✅" if result.passed else "❌ " + ", ".join(result.failed_checks)
                    judged = [c for t in result.turns for c in t.judge_fails]
                    note = f"  (judge: {', '.join(judged)})" if judged else ""
                    print(f"[{done}/{total}] {question.id}{f' #{repeat}' if args.repeat > 1 else ''}: {mark}{note}")
                    if done < total:
                        time.sleep(args.pause)                 # tokens-per-minute quotas
        finally:
            # The eval conversations are not real users: remove them even after Ctrl+C
            conn.execute("DELETE FROM conversation WHERE conversation_id LIKE %s", (f"eval-{run.run_id}-%",))

    report = markdown(run, previous_run(run.run_id))
    path = save(run, report)
    print(f"\n{report.splitlines()[2]}\nReport: {path}")
    if args.baseline:
        print(f"Baseline: {save_baseline(run, args.baseline)}  (commit it)")


if __name__ == "__main__":
    main()