"""Load the model ladder from models.yaml (ADR-003).

Two ideas, kept separate on purpose:
  * Rung  = a quality level (medium, large). The agent climbs a rung only when the
            validator rejects the answer twice (ADR-004).
  * Chain = the providers that can serve a rung, in order. LangChain's
            ModelFallbackMiddleware moves to the next one when a call fails.

Usage:
    ladder = load_ladder()                 # profile from MODEL_PROFILE, default "production"
    rung = ladder[0]
    rung.primary                           # the chat model to give create_agent(model=...)
    rung.fallback_middleware               # middleware to give create_agent(middleware=[...])
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain_core.language_models import BaseChatModel

from agent import config  # noqa: F401  (loads .env before the API keys are read)

log = logging.getLogger(__name__)

MODELS_FILE = Path(__file__).with_name("models.yaml")

# Which environment variable holds each provider's key (None = no key needed)
_KEY_ENV = {"groq": "GROQ_API_KEY", "openrouter": "OPENROUTER_API_KEY", "ollama": None}
OPENROUTER_URL = "https://openrouter.ai/api/v1"


def family(model: str | None) -> str | None:
    """The model's family, from its id: 'openai/gpt-oss-20b' -> 'openai',
    'qwen/qwen3.8-27b' -> 'qwen', 'qwen3:8b' (Ollama) -> 'qwen3'. A judge is lenient
    with answers of its own family (ADR-006)."""
    if not model:
        return None
    return model.split("/")[0] if "/" in model else re.split(r"[-:]", model)[0]


@dataclass(frozen=True)
class ModelSpec:
    """One entry of a chain: who serves it and which model."""

    provider: str
    model: str
    timeout_s: float | None = None               # overrides defaults.timeout_s (the judge writes more)

    @property
    def label(self) -> str:                      # e.g. "groq:qwen/qwen3.8-27b", for logs
        return f"{self.provider}:{self.model}"


@dataclass
class Rung:
    """One quality level, with its providers already built as chat models."""

    name: str
    specs: list[ModelSpec]
    models: list[BaseChatModel] = field(repr=False)

    @property
    def primary(self) -> BaseChatModel:
        return self.models[0]

    @property
    def fallback_middleware(self) -> ModelFallbackMiddleware | None:
        """Tries the other providers of this rung, in order, when the primary fails."""
        if len(self.models) < 2:
            return None
        return ModelFallbackMiddleware(self.models[1], *self.models[2:])


def build_chat_model(spec: ModelSpec, defaults: dict) -> BaseChatModel:
    """Create the LangChain chat model for one provider entry."""
    common = {
        "temperature": defaults.get("temperature", 0.1),
        "max_retries": defaults.get("max_retries", 0),
        "timeout": spec.timeout_s or defaults.get("timeout_s", 30),
    }
    if spec.provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=spec.model, api_key=os.environ["GROQ_API_KEY"], **common)

    if spec.provider == "openrouter":
        # OpenRouter speaks the OpenAI API: same client, different base URL.
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=spec.model, base_url=OPENROUTER_URL, api_key=os.environ["OPENROUTER_API_KEY"],
            default_headers={"X-Title": "fuel-assistant-pt"},   # optional: names the app on OpenRouter
            **common,
        )

    if spec.provider == "ollama":
        from langchain_ollama import ChatOllama
        # Local: no key, no quota. num_ctx must hold the prompt + tool results.
        return ChatOllama(model=spec.model, temperature=common["temperature"], num_ctx=16384,
                          base_url=os.getenv("OLLAMA_URL", "http://localhost:11434"))

    raise ValueError(f"Unknown provider '{spec.provider}' in {MODELS_FILE.name}")


def load_ladder(profile: str | None = None, path: Path = MODELS_FILE) -> list[Rung]:
    """Read one profile from models.yaml and build its rungs, lowest first.

    Providers whose API key is missing are skipped with a warning, so the app
    still runs with a shorter chain. A rung left with no provider is an error.
    """
    profile = profile or os.getenv("MODEL_PROFILE", "production")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if profile not in data["profiles"]:
        raise ValueError(f"Profile '{profile}' not in {path.name}: {sorted(data['profiles'])}")
    defaults = data.get("defaults", {})

    ladder: list[Rung] = []
    for entry in data["profiles"][profile]:
        specs = []
        for item in entry["chain"]:
            spec = ModelSpec(item["provider"], item["model"], item.get("timeout_s"))
            key_env = _KEY_ENV.get(spec.provider)
            if key_env and not os.getenv(key_env):
                log.warning("Skipping %s: %s is not set", spec.label, key_env)
                continue
            specs.append(spec)
        if not specs:
            raise RuntimeError(f"Rung '{entry['rung']}' has no usable provider: set its API keys")
        models = [build_chat_model(s, defaults) for s in specs]
        ladder.append(Rung(name=entry["rung"], specs=specs, models=models))
        log.info("Rung %s: %s", entry["rung"], " -> ".join(s.label for s in specs))
    return ladder