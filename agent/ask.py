"""Ask the assistant from the terminal and see what happened inside.

    python -m agent.ask "gasóleo mais barato perto do NorteShopping"
    python -m agent.ask "compensa ir a Santo Tirso?" --lat 41.18 --lon -8.65

Uses MODEL_PROFILE (default production) and DATABASE_URL from .env.
"""

import argparse
import logging

import psycopg

from agent import config
from agent.assistant import ask


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the fuel assistant one question.")
    parser.add_argument("question")
    parser.add_argument("--lat", type=float, help="shared location latitude")
    parser.add_argument("--lon", type=float, help="shared location longitude")
    parser.add_argument("-v", "--verbose", action="store_true", help="show logs")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")

    shared = (args.lat, args.lon) if args.lat is not None and args.lon is not None else None
    with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
        reply = ask(args.question, conn, shared_location=shared)

    answer, trace = reply.answer, reply.trace
    print(f"\n[{answer.type}]\n{answer.text}")
    if answer.options:
        print("\nOpções:", " | ".join(answer.options))
    print("\n--- trace ---")
    print(f"rung: {trace.rung or 'deterministic fallback'} | attempts: {trace.attempts} | {trace.seconds}s")
    for call in trace.tool_calls or ["(no tools)"]:
        print(f"tool: {call}")
    for i, errors in enumerate(trace.rejections, start=1):
        print(f"rejected #{i}: {errors}")
    for error in trace.errors:
        print(f"error: {error}")


if __name__ == "__main__":
    main()