"""Readable, safe descriptions of exceptions (ADR-003).

SDKs wrap the real problem: the Groq and OpenAI clients report "Connection error."
when the cause is a rejected corporate certificate. `describe` follows the chain of
causes to the root, and removes account identifiers before the text is logged,
shown in a trace or written to an evaluation report.
"""

from __future__ import annotations

import re

# Identifiers that must not end up in logs or committed reports
_SECRETS = [
    (re.compile(r"\borg_[A-Za-z0-9]+"), "org_…"),                         # Groq organization id
    (re.compile(r"\b(sk|gsk|sk-or-v1)[-_][A-Za-z0-9_-]{8,}"), r"\1-…"),   # API keys, if a message ever echoes one
]


def scrub(text: str) -> str:
    """Remove account identifiers from a message."""
    for pattern, replacement in _SECRETS:
        text = pattern.sub(replacement, text)
    return text


def root_cause(exc: BaseException) -> BaseException:
    """The innermost exception: the one that says what really happened."""
    while exc.__cause__ is not None or (exc.__context__ is not None and not exc.__suppress_context__):
        exc = exc.__cause__ or exc.__context__
    return exc


def describe(exc: BaseException, limit: int = 200) -> str:
    """'APIConnectionError: Connection error. <- ConnectError: [SSL: CERTIFICATE_VERIFY_FAILED] ...'"""
    text = f"{type(exc).__name__}: {exc}"
    cause = root_cause(exc)
    if cause is not exc:
        text += f" <- {type(cause).__name__}: {cause}"
    text = scrub(" ".join(text.split()))                                   # one line, no secrets
    return text if len(text) <= limit else text[: limit - 1] + "…"