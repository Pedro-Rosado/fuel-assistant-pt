"""Run the evaluation questions against the real assistant (ADR-006).

    python -m evals.run                      # all 30 questions (15-25 min: free-tier quotas)
    python -m evals.run --only near worth    # questions whose id starts with these
    python -m evals.run --pause 20           # more seconds between questions (tokens per minute)
    python -m evals.run --baseline "first baseline"   # full run, report also copied to evals/baselines/

Every question is a conversation (agent/conversation.py), one turn after another,
exactly as a user would have it. The report goes to evals/runs/<date_time>.md,
compared with the previous run; the details go to the .json next to it.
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
from agent.models import load_ladder
from evals.checks import check_turn
from evals.dataset import Question, load_questions
from evals.report import QuestionResult, Run, TurnResult, markdown, previous_run, save, save_baseline
from ingestion.config import LOCAL_TZ

log = logging.getLogger("evals")


def run_question(question: Question, conn: psycopg.Connection, ladder, run_id: str) -> QuestionResult:
    """All turns of one question, in one conversation. A crash fails that turn, not the run."""
    result = QuestionResult(id=question.id, category=question.category)
    conversation_id = f"eval-{run_id}-{question.id}"
    for turn in question.turns:
        ctx = AgentContext(conn=conn, shared_location=question.location)     # one per turn, like a request
        try:
            reply = converse(turn.ask, conn, conversation_id, ladder=ladder, context=ctx)
        except Exception as exc:  # noqa: BLE001 - record it and go on with the next question
            log.exception("%s crashed", question.id)
            result.turns.append(TurnResult(ask=turn.ask, question=turn.ask, error=describe(exc)))
            break                                   # later turns depend on this one
        trace = reply.trace
        result.turns.append(TurnResult(
            ask=turn.ask, question=reply.question, type=reply.answer.type, text=reply.answer.text,
            checks=check_turn(turn.expect, reply.answer, trace, reply.model_text),
            rung=trace.rung, model=trace.model, primary=trace.primary, attempts=trace.attempts,
            seconds=trace.seconds, model_calls=trace.model_calls, tokens_in=trace.tokens_in,
            tokens_cached=trace.tokens_cached, tokens_out=trace.tokens_out,
            tool_calls=trace.tool_calls, rejections=trace.rejections, provider_errors=trace.errors))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the assistant on evals/questions.yaml.")
    parser.add_argument("--only", nargs="*", help="id prefixes, e.g. near worth-01")
    parser.add_argument("--pause", type=float, default=5.0, help="seconds between questions (default 5)")
    parser.add_argument("--baseline", metavar="DESCRIPTION",
                        help="also keep the report as a milestone in evals/baselines/ (full runs only)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    if args.baseline and args.only:
        parser.error("--baseline needs every question: remove --only")   # a partial run is no milestone
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")

    questions = load_questions(only=args.only)
    profile = os.getenv("MODEL_PROFILE", "production")
    ladder = load_ladder(profile)                                     # built once for the whole run
    run = Run(run_id=datetime.now(LOCAL_TZ).strftime("%Y-%m-%d_%H%M"), profile=profile)
    print(f"Run {run.run_id}: {len(questions)} questions, profile {profile}")

    with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
        try:
            for i, question in enumerate(questions, start=1):
                result = run_question(question, conn, ladder, run.run_id)
                run.questions.append(result)
                mark = "✅" if result.passed else "❌ " + ", ".join(result.failed_checks)
                print(f"[{i}/{len(questions)}] {question.id}: {mark}")
                if i < len(questions):
                    time.sleep(args.pause)                            # tokens-per-minute quotas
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