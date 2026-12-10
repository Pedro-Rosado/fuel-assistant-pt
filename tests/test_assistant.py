"""Tests for the full question loop (agent/assistant.py) with SCRIPTED fake models:
each test decides exactly what the "model" says, to prove every path:
accept, retry with errors, climb a rung, provider failure, deterministic fallback.
Tools run for real against the database with a faked DGEG."""

import os

import httpx
import psycopg
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage

from agent.agent_tools import AgentContext
from agent.assistant import ask
from agent.models import ModelSpec, Rung
from agent.tools import live_prices as lp
from ingestion import config as ingestion_config
from ingestion.dgeg_client import DgegClient

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


class ScriptedModel(GenericFakeChatModel):
    """Returns the given messages in order; accepts tools like a real chat model."""

    def bind_tools(self, tools, **kwargs):
        return self


class BrokenModel(GenericFakeChatModel):
    """Every call fails, like a provider out of quota."""

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, *args, **kwargs):
        raise RuntimeError("429 quota exceeded")


def _rung(name: str, model) -> Rung:
    return Rung(name=name, specs=[ModelSpec("fake", name)], models=[model])


SEARCH = AIMessage(content="", tool_calls=[{"name": "find_cheapest_nearby", "id": "call-1",
                                            "args": {"place": "Matosinhos", "fuel": "gasoleo_simples",
                                                     "radius_km": 10}}])


@pytest.fixture()
def env(monkeypatch):
    """A DB connection, an AgentContext with a fake DGEG, and the id of a real station."""
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)
    lp.clear_cache()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        sid, name, lat, lon = conn.execute(
            """
            SELECT station_id, name, ST_Y(geom::geometry), ST_X(geom::geometry)
            FROM station
            WHERE is_current AND municipality = 'Matosinhos' AND geom IS NOT NULL
            ORDER BY station_id
            LIMIT 1
            """
        ).fetchone()

        def handler(request: httpx.Request) -> httpx.Response:
            row = {"Id": sid, "Nome": name, "Municipio": "Matosinhos", "Preco": "1,919 €",
                   "DataAtualizacao": "2026-12-09 08:30", "Latitude": lat, "Longitude": lon, "Quantidade": 1}
            return httpx.Response(200, json={"status": True, "resultado": [row]})

        ctx = AgentContext(conn=conn, dgeg=DgegClient(httpx.MockTransport(handler)))
        yield conn, ctx, sid
    lp.clear_cache()


def test_valid_answer_on_first_try(env):
    conn, ctx, sid = env
    model = ScriptedModel(messages=iter([
        SEARCH,
        AIMessage(content=f"TYPE: answer\nO mais barato é o {{station:{sid}}}, a {{price:{sid}:2101}}.",
                  usage_metadata={"input_tokens": 3000, "output_tokens": 40, "total_tokens": 3040,
                                  "input_token_details": {"cache_read": 2000}}),
    ]))
    reply = ask("gasóleo barato em Matosinhos", conn, ladder=[_rung("medium", model)], context=ctx)

    assert reply.answer.type == "answer"
    assert "1,919 €/l" in reply.answer.text                      # rendered from the tool result
    assert reply.trace.rung == "medium" and reply.trace.attempts == 1
    assert reply.trace.tool_calls[0].startswith("find_cheapest_nearby(place='Matosinhos'")
    assert reply.trace.model_calls == 2                              # the tool call, then the answer
    assert (reply.trace.tokens_in, reply.trace.tokens_cached, reply.trace.tokens_out) == (3000, 2000, 40)


def test_rejected_answer_is_retried_with_the_errors(env):
    conn, ctx, sid = env
    model = ScriptedModel(messages=iter([
        SEARCH,
        AIMessage(content="TYPE: answer\nO mais barato custa 1,85 €."),           # typed by hand
        AIMessage(content=f"TYPE: answer\nO mais barato é o {{station:{sid}}}, a {{price:{sid}:2101}}."),
    ]))
    reply = ask("gasóleo barato em Matosinhos", conn, ladder=[_rung("medium", model)], context=ctx)

    assert reply.trace.attempts == 2 and reply.trace.rung == "medium"
    assert len(reply.trace.tool_calls) == 1                          # the retry does not repeat the search
    assert any("typed by hand" in e for e in reply.trace.rejections[0])
    assert "1,85" not in reply.answer.text                          # the invented price never shows


def test_two_rejections_climb_to_the_next_rung(env):
    conn, ctx, sid = env
    weak = ScriptedModel(messages=iter([
        SEARCH,
        AIMessage(content="O mais barato é ali."),                                 # no TYPE line
        AIMessage(content="TYPE: answer\nVai ao {station:999999}."),               # invented station
    ]))
    strong = ScriptedModel(messages=iter([
        SEARCH,
        AIMessage(content=f"TYPE: answer\n{{station:{sid}}}: {{price:{sid}:2101}}."),
    ]))
    reply = ask("gasóleo barato em Matosinhos", conn,
                ladder=[_rung("medium", weak), _rung("large", strong)], context=ctx)

    assert reply.trace.rung == "large"
    assert reply.trace.attempts == 3
    assert len(reply.trace.rejections) == 2


def test_provider_failure_moves_to_the_next_rung(env):
    conn, ctx, sid = env
    strong = ScriptedModel(messages=iter([
        SEARCH,
        AIMessage(content=f"TYPE: answer\n{{station:{sid}}}: {{price:{sid}:2101}}."),
    ]))
    reply = ask("gasóleo barato em Matosinhos", conn,
                ladder=[_rung("medium", BrokenModel(messages=iter([]))), _rung("large", strong)], context=ctx)

    assert reply.trace.rung == "large"
    assert "429" in reply.trace.errors[0]


def test_nothing_valid_uses_the_deterministic_fallback(env):
    conn, ctx, sid = env
    bad = ScriptedModel(messages=iter([
        SEARCH,
        AIMessage(content="TYPE: answer\nCusta 1,85 €."),
        AIMessage(content="TYPE: answer\nCusta mesmo 1,85 €."),
    ]))
    reply = ask("gasóleo barato em Matosinhos", conn, ladder=[_rung("medium", bad)], context=ctx)

    assert reply.answer.used_fallback
    assert reply.trace.rung is None
    assert "1,919 €/l" in reply.answer.text                          # real value, from the Evidence
    assert "1,85" not in reply.answer.text


def test_thinking_blocks_are_removed(env):
    conn, ctx, sid = env
    model = ScriptedModel(messages=iter([
        AIMessage(content="<think>o utilizador quer carros, fora do âmbito</think>\n"
                          "TYPE: refusal\nNão consigo ajudar com a escolha de carros."),
    ]))
    reply = ask("qual o melhor carro?", conn, ladder=[_rung("medium", model)], context=ctx)
    assert reply.answer.type == "refusal"
    assert "<think>" not in reply.answer.text


def test_history_is_sent_for_follow_ups(env):
    conn, ctx, sid = env
    seen = []

    class Recording(ScriptedModel):
        def _generate(self, messages, *args, **kwargs):
            seen.extend(m.content for m in messages)
            return super()._generate(messages, *args, **kwargs)

    model = Recording(messages=iter([AIMessage(content="TYPE: clarification\nDe onde partes?")]))
    ask("e de gasolina?", conn, history=[HumanMessage("gasóleo barato em Matosinhos")],
        ladder=[_rung("medium", model)], context=ctx)
    assert "gasóleo barato em Matosinhos" in seen


def test_the_model_that_answered_is_recorded():
    """The provider chain can switch models silently; the response metadata tells which one answered."""
    from agent.assistant import _model_name
    messages = [AIMessage(content="", tool_calls=[]),
                AIMessage(content="TYPE: answer\n...", response_metadata={"model_name": "openai/gpt-oss-20b"})]
    assert _model_name(messages) == "openai/gpt-oss-20b"
    assert _model_name([AIMessage(content="x", response_metadata={"model": "qwen3:8b"})]) == "qwen3:8b"   # Ollama
    assert _model_name([]) is None