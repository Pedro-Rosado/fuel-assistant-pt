"""Production tracing (server/tracing.py): off by default, and a trace problem never
breaks an answer. No request leaves the machine: the Langfuse client is faked."""

import pytest

from server import tracing


@pytest.fixture()
def keys(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")


def test_off_unless_switched_on_and_both_keys_are_set(monkeypatch, keys):
    monkeypatch.delenv("LANGFUSE_TRACING", raising=False)
    assert not tracing.enabled()                                  # keys alone do not trace
    monkeypatch.setenv("LANGFUSE_TRACING", "true")
    assert tracing.enabled()
    monkeypatch.delenv("LANGFUSE_SECRET_KEY")
    assert not tracing.enabled()


def test_off_means_no_callbacks_and_nothing_to_close(monkeypatch):
    monkeypatch.delenv("LANGFUSE_TRACING", raising=False)
    with tracing.turn("conv-1", "gasóleo em Braga") as turn:
        assert turn.callbacks == [] and turn.span is None
        turn.finish(output="x", metadata={"rung": "medium"})       # does nothing, raises nothing


def test_a_broken_langfuse_still_answers(monkeypatch, keys):
    monkeypatch.setenv("LANGFUSE_TRACING", "true")

    def broken():
        raise RuntimeError("langfuse is down")

    monkeypatch.setattr(tracing, "_langfuse", broken)
    with tracing.turn("conv-1", "gasóleo em Braga") as turn:      # no exception reaches the API
        assert turn.callbacks == []


def test_on_the_span_gets_the_output_and_metadata(monkeypatch, keys):
    monkeypatch.setenv("LANGFUSE_TRACING", "true")
    updates = []

    class Span:
        def update(self, **kwargs):
            updates.append(kwargs)

    class Client:
        def start_as_current_observation(self, **kwargs):
            assert kwargs["input"] == "gasóleo em Braga" and kwargs["name"] == "chat"
            from contextlib import nullcontext
            return nullcontext(Span())

    monkeypatch.setattr(tracing, "_langfuse", lambda: Client())
    with tracing.turn("conv-1", "gasóleo em Braga") as turn:
        assert len(turn.callbacks) == 1                           # the LangChain handler
        turn.finish(output="Resposta", metadata={"rung": "medium"})
    assert updates == [{"output": "Resposta", "metadata": {"rung": "medium"}}]