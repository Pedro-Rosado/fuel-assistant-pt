"""Conversations with memory (agent/conversation.py), with SCRIPTED fake models.

Each test runs two turns of one conversation, like a user would: the second turn
must use what the first one left in memory (a pending choice, the last search).
The answer cache is off (use_cache=False) except in the test that is about it."""

import json
import os
import uuid

import httpx
import psycopg
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import config as agent_config
from agent import answer_cache, memory
from agent.agent_tools import AgentContext
from agent.conversation import converse, match_choice
from agent.models import ModelSpec, Rung
from agent.tools import live_prices as lp
from agent.tools.schemas import Location
from ingestion import config as ingestion_config
from ingestion.dgeg_client import DgegClient

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")

TAVIRA = Location(label="São Pedro (Tavira)", lat=37.13, lon=-7.65, source="gazetteer")
SINTRA = Location(label="São Pedro (Sintra)", lat=38.79, lon=-9.38, source="gazetteer")
PENDING = memory.Pending(question="gasolina perto de São Pedro", query="São Pedro", options=[TAVIRA, SINTRA])


# -----------------------------------------------------------------------------
# Pure: which option does a message pick?
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("message, expected", [
    ("São Pedro (Sintra)", SINTRA),      # the button's label
    ("sao pedro (sintra)", SINTRA),      # typed, without accents
    ("1", TAVIRA),                       # the option's number
    ("3", None),                         # no such option
    ("e em Braga?", None),               # a new question, not a choice
])
def test_match_choice(message, expected):
    assert match_choice(PENDING, message) == expected


def test_no_pending_question_means_no_choice():
    assert match_choice(None, "1") is None


# -----------------------------------------------------------------------------
# Two-turn conversations (database + fakes)
# -----------------------------------------------------------------------------
class Scripted(GenericFakeChatModel):
    """Says the given messages in order, accepts tools, and records what it was sent."""

    seen: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.seen.extend(m.content for m in messages)
        return super()._generate(messages, *args, **kwargs)


def _model(*messages) -> Scripted:
    return Scripted(messages=iter(messages), seen=[])


def _ladder(model) -> list[Rung]:
    return [Rung(name="medium", specs=[ModelSpec("fake", "medium")], models=[model])]


def _call(name: str, **args) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "id": f"call-{uuid.uuid4().hex[:6]}", "args": args}])


@pytest.fixture()
def world(monkeypatch):
    """DB connection, a fresh conversation id, and a factory of per-turn contexts.
    The fake DGEG sells the stations in `stations` at 1,919 €, 1,929 €, ...; ORS: 1 km / 2 min more."""
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)
    monkeypatch.setattr(agent_config, "ORS_API_KEY", "test-key")
    lp.clear_cache()
    stations: list[tuple] = []

    def dgeg(request: httpx.Request) -> httpx.Response:
        rows = [{"Id": sid, "Nome": name, "Municipio": mun, "Preco": f"{1.919 + i / 100:.3f}".replace(".", ",") + " €",
                 "DataAtualizacao": "2026-12-09 08:30", "Latitude": lat, "Longitude": lon, "Quantidade": 1}
                for i, (sid, name, mun, lat, lon) in enumerate(stations)]
        return httpx.Response(200, json={"status": True, "resultado": rows})

    def ors(request: httpx.Request) -> httpx.Response:
        n = len(json.loads(request.content)["destinations"])
        return httpx.Response(200, json={"distances": [[1.0] + [2.0] * (n - 1)],
                                         "durations": [[120.0] + [240.0] * (n - 1)]})

    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        cid = f"test-{uuid.uuid4()}"

        def new_context() -> AgentContext:          # one per turn, like one HTTP request
            return AgentContext(conn=conn, dgeg=DgegClient(httpx.MockTransport(dgeg)),
                                http=httpx.Client(transport=httpx.MockTransport(ors)))

        def stations_near(lat: float, lon: float, n: int) -> list[int]:
            """DGEG will sell these stations, the nearest first and cheapest first."""
            stations[:] = conn.execute(
                """
                SELECT station_id, name, municipality, ST_Y(geom::geometry), ST_X(geom::geometry)
                FROM station
                WHERE is_current AND geom IS NOT NULL
                ORDER BY ST_Distance(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)
                LIMIT %s
                """, (lon, lat, n)).fetchall()
            return [row[0] for row in stations]

        yield conn, cid, new_context, stations_near
        conn.execute("DELETE FROM conversation WHERE conversation_id = %s", (cid,))
    lp.clear_cache()


@needs_db
def test_click_on_an_option_answers_the_original_question(world):
    conn, cid, new_context, stations_near = world

    # Turn 1: ambiguous place -> clarification with buttons, remembered as pending
    first = converse("gasolina perto de São Pedro", conn, cid, context=new_context(), use_cache=False,
                     ladder=_ladder(_model(
        _call("find_cheapest_nearby", place="São Pedro", fuel="gasolina_95"),
        AIMessage(content="TYPE: clarification\nEncontrei vários sítios com esse nome. Qual deles?"))))
    assert first.answer.type == "clarification" and len(first.answer.options) >= 2
    choice = first.answer.options[0]
    pending = memory.load(conn, cid).pending
    target = next(o for o in pending.options if o.label == choice)

    # Turn 2: the click. The model asks for "São Pedro" again; the code knows which one.
    stations_near(target.lat, target.lon, 1)
    ctx = new_context()
    second = converse(choice, conn, cid, context=ctx, use_cache=False, ladder=_ladder(_model(
        _call("find_cheapest_nearby", place="São Pedro", fuel="gasolina_95", radius_km=50),
        AIMessage(content="TYPE: answer\nAqui tens o mais barato."))))

    assert second.question == f"gasolina perto de São Pedro — {choice}"     # the original question
    assert ctx.last_nearby.location.label == choice                         # no second "qual deles?"
    assert memory.load(conn, cid).pending is None                           # the choice is closed

    # Turn 3: "e gasóleo?" The model rewrites the label its own way; the place is remembered.
    rewritten = choice.replace(" (", ", ").rstrip(")")                      # "São Pedro, Tavira"
    ctx = new_context()
    third = converse("e gasóleo?", conn, cid, context=ctx, use_cache=False, ladder=_ladder(_model(
        _call("find_cheapest_nearby", place=rewritten, fuel="gasoleo_simples", radius_km=50),
        AIMessage(content="TYPE: answer\nAqui tens o mais barato."))))
    assert third.answer.type == "answer"
    assert ctx.last_nearby.location.label == choice                         # same place, no new question


@needs_db
def test_worth_it_follow_up_uses_the_last_search(world):
    conn, cid, new_context, stations_near = world
    lat, lon = conn.execute("SELECT ST_Y(geom::geometry), ST_X(geom::geometry) FROM place "
                            "WHERE place_type = 'municipality' AND name = 'Matosinhos'").fetchone()
    sid, other, _ = stations_near(lat, lon, 3)             # sid: nearest and cheapest (1,919 €)

    # Turn 1: a search; its answer is remembered without the price
    converse("gasóleo barato em Matosinhos", conn, cid, context=new_context(), use_cache=False,
             ladder=_ladder(_model(
        _call("find_cheapest_nearby", place="Matosinhos", fuel="gasoleo_simples", radius_km=10),
        AIMessage(content=f"TYPE: answer\nO mais barato é o {{station:{sid}}}, a {{price:{sid}:2101}}."))))
    remembered = memory.load(conn, cid).turns[-1].assistant
    assert "[preço]" in remembered and "1,919" not in remembered

    # Turn 2: "compensa ir lá?" in a NEW request: the search comes from memory.
    # (worth-it compares the others against the nearest one, so it is asked about `other`)
    model = _model(
        _call("check_worth_it"),
        AIMessage(content=f"TYPE: answer\n{{worth:{other}}}."))
    second = converse("compensa ir lá?", conn, cid, context=new_context(), use_cache=False,
                      ladder=_ladder(model))

    assert second.trace.rejections == [] and not second.answer.used_fallback
    text = second.answer.text.lower()
    assert "poupas" in text or "não compensa" in text          # also "é mais caro", which says "não compensa"
    assert any("[preço]" in str(text) for text in model.seen)              # the model saw turn 1, without facts


@needs_db
def test_a_repeated_first_question_is_answered_from_the_cache(world):
    conn, cid, new_context, stations_near = world
    lat, lon = conn.execute("SELECT ST_Y(geom::geometry), ST_X(geom::geometry) FROM place "
                            "WHERE place_type = 'municipality' AND name = 'Matosinhos'").fetchone()
    sid, other, _ = stations_near(lat, lon, 3)
    question = f"gasóleo barato em Matosinhos {uuid.uuid4().hex[:8]}"      # unique: no hit from earlier runs
    other_cid = f"test-{uuid.uuid4()}"

    class Broken(Scripted):
        def _generate(self, *args, **kwargs):
            raise AssertionError("a model was called")

    try:
        # User 1: the models answer, and the answer is cached
        first = converse(question, conn, cid, context=new_context(), ladder=_ladder(_model(
            _call("find_cheapest_nearby", place="Matosinhos", fuel="gasóleo", radius_km=10),
            AIMessage(content=f"TYPE: answer\nO mais barato é o {{station:{sid}}}, a {{price:{sid}:2101}}."))))
        assert first.trace.rung == "medium"

        # User 2, same question written differently: no model at all, the same answer
        again = converse(question.upper() + "?", conn, other_cid, context=new_context(),
                         ladder=_ladder(Broken(messages=iter([]))))
        assert again.trace.rung == "cache" and again.trace.model_calls == 0
        assert again.answer.text == first.answer.text

        # ... and the cached turn left a real memory: "compensa ir lá?" works for user 2
        model = _model(_call("check_worth_it"),
                       AIMessage(content=f"TYPE: answer\n{{worth:{other}}}."))
        follow = converse("compensa ir lá?", conn, other_cid, context=new_context(), ladder=_ladder(model))
        assert follow.trace.rejections == [] and not follow.answer.used_fallback
    finally:
        conn.execute("DELETE FROM conversation WHERE conversation_id = %s", (other_cid,))
        conn.execute("DELETE FROM answer_cache WHERE cache_key = %s",
                     (answer_cache.cache_key(question, None),))