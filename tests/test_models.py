"""Tests for the model ladder (ADR-003). Builds chat model objects only:
no request is sent, so fake API keys are enough."""

import pytest
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from agent.models import OPENROUTER_URL, load_ladder


@pytest.fixture()
def keys(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter")


def test_production_has_two_rungs_in_order(keys):
    ladder = load_ladder("production")
    assert [r.name for r in ladder] == ["medium", "large"]


def test_every_rung_starts_on_groq_and_has_two_providers(keys):
    """The RULE, not today's model names (those change with the free catalogs):
    Groq first (fastest), and a second provider in every rung, so one provider down
    or blocked never empties a rung (2026-12-10: Groq blocked by a corporate proxy)."""
    for rung in load_ladder("production"):
        assert isinstance(rung.primary, ChatGroq)
        assert {spec.provider for spec in rung.specs} >= {"groq", "openrouter"}
        assert isinstance(rung.fallback_middleware, ModelFallbackMiddleware)
        for spec, model in zip(rung.specs, rung.models):
            if spec.provider == "openrouter":
                assert isinstance(model, ChatOpenAI)
                assert str(model.openai_api_base) == OPENROUTER_URL


def test_no_silent_retries_inside_a_provider(keys):
    # The chain handles failures; a provider must fail fast, not retry for a minute
    for rung in load_ladder("production"):
        for model in rung.models:
            assert model.max_retries == 0


def test_missing_key_skips_that_provider(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    for rung in load_ladder("production"):
        # Only the providers with a key remain, whatever models.yaml lists
        assert all(spec.provider != "openrouter" for spec in rung.specs)
        assert all(isinstance(m, ChatGroq) for m in rung.models)


def test_no_keys_at_all_is_an_error(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="no usable provider"):
        load_ladder("production")


def test_local_profile_needs_no_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    ladder = load_ladder("local")
    assert isinstance(ladder[0].primary, ChatOllama)


def test_profile_from_environment(monkeypatch):
    monkeypatch.setenv("MODEL_PROFILE", "local")
    assert isinstance(load_ladder()[0].primary, ChatOllama)


def test_unknown_profile(keys):
    with pytest.raises(ValueError, match="not in models.yaml"):
        load_ladder("nope")