"""Ask the assistant from the terminal and see what happened inside.

    python -m agent.ask "gasóleo mais barato perto do NorteShopping"
    python -m agent.ask "compensa ir a Santo Tirso?" --lat 41.18 --lon -8.65
    python -m agent.ask --chat                      # a conversation, with memory

In --chat mode, answer a clarification with the option's number ("1") or its text,
like clicking a button. An empty line or "sair" ends the conversation.

Uses MODEL_PROFILE (default production) and DATABASE_URL from .env.
"""

import argparse
import logging
import uuid

import psycopg

from agent import config
from agent.assistant import Trace, ask
from agent.answer import FinalAnswer
from agent.conversation import converse


def _show(answer: FinalAnswer, trace: Trace) -> None:
    """The answer, the buttons, and what happened inside."""
    print(f"\n[{answer.type}]\n{answer.text}")
    if answer.options:
        print("\nOpções: " + " | ".join(f"{i}. {o}" for i, o in enumerate(answer.options, start=1)))
    print("\n--- trace ---")
    print(f"rung: {trace.rung or 'deterministic fallback'} | attempts: {trace.attempts} | {trace.seconds}s")
    for call in trace.tool_calls or ["(no tools)"]:
        print(f"tool: {call}")
    for i, errors in enumerate(trace.rejections, start=1):
        print(f"rejected #{i}: {errors}")
    for error in trace.errors:
        print(f"error: {error}")


def _chat(conn: psycopg.Connection, shared: tuple[float, float] | None) -> None:
    """A conversation in the terminal: every message goes through the memory."""
    conversation_id = f"cli-{uuid.uuid4()}"
    print(f"Conversa {conversation_id}. Linha vazia ou 'sair' para terminar.")
    while True:
        message = input("\ntu> ").strip()
        if message.lower() in {"", "sair"}:
            break
        reply = converse(message, conn, conversation_id, shared_location=shared)
        if reply.question != message:                     # a choice became the full question
            print(f"(pergunta: {reply.question})")
        _show(reply.answer, reply.trace)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the fuel assistant.")
    parser.add_argument("question", nargs="?", help="one question (omit with --chat)")
    parser.add_argument("--chat", action="store_true", help="a conversation with memory")
    parser.add_argument("--lat", type=float, help="shared location latitude")
    parser.add_argument("--lon", type=float, help="shared location longitude")
    parser.add_argument("-v", "--verbose", action="store_true", help="show logs")
    args = parser.parse_args()
    if not args.chat and not args.question:
        parser.error("give a question, or use --chat")
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")

    shared = (args.lat, args.lon) if args.lat is not None and args.lon is not None else None
    with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
        if args.chat:
            _chat(conn, shared)
        else:
            reply = ask(args.question, conn, shared_location=shared)
            _show(reply.answer, reply.trace)


if __name__ == "__main__":
    main()