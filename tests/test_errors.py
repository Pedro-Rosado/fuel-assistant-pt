"""agent/errors.py: the real cause behind "Connection error.", without account ids."""

from agent.errors import describe, root_cause, scrub


def _wrapped() -> Exception:
    """What the Groq SDK raised on 2026-12-10 behind the corporate proxy."""
    try:
        try:
            raise OSError("[SSL: CERTIFICATE_VERIFY_FAILED] self-signed certificate in certificate chain")
        except OSError as ssl_error:
            raise ConnectionError("ConnectError") from ssl_error
    except ConnectionError as connect_error:
        try:
            raise RuntimeError("Connection error.") from connect_error
        except RuntimeError as exc:
            return exc


def test_root_cause_is_the_innermost_exception():
    assert "CERTIFICATE_VERIFY_FAILED" in str(root_cause(_wrapped()))


def test_describe_shows_the_wrapper_and_the_root_cause():
    text = describe(_wrapped())
    assert text.startswith("RuntimeError: Connection error. <- OSError:")
    assert "CERTIFICATE_VERIFY_FAILED" in text


def test_account_identifiers_are_removed():
    text = scrub("Rate limit reached in organization `org_01m9dx8by9e87v9kcw01h3f60j`, key gsk_abcdefghijklmnop")
    assert "org_01m9" not in text and "abcdefghijklmnop" not in text
    assert "org_…" in text


def test_long_messages_are_cut():
    assert len(describe(ValueError("x" * 500), limit=50)) == 50