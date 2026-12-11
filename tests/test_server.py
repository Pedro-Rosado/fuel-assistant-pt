"""The public API (server/main.py): validation, answers with map points, usage limits,
the cache over the limit, CORS and errors. Scripted models and fake DGEG / ORS
(tests/test_conversation.py); the database is real (usage, conversation, answer_cache)."""

import random
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agent import answer_cache
from server import config as server_config
from server import limits
from server import main as server_main
from tests.test_conversation import Scripted, _call, _ladder, _model, needs_db, world  # noqa: F401

pytestmark = needs_db


class Broken(Scripted):
    def _generate(self, *args, **kwargs):
        raise AssertionError("a model was called")


@pytest.fixture()
def api(world, monkeypatch):
    """A client of the real app, on the test database, on a day of its own (so the
    limits start at zero and other tests' counts do not interfere)."""
    conn, _, new_context, stations_near = world
    day = date(1990, 1, 1) + timedelta(days=random.randrange(10_000))
    monkeypatch.setattr(server_main, "today", lambda: day)
    script: dict = {"ladder": _ladder(Broken(messages=iter([])))}      # each test sets its own models

    def conn_override():
        yield conn

    server_main.app.dependency_overrides.update({
        server_main.get_conn: conn_override,
        server_main.get_ladder: lambda: script["ladder"],
        server_main.get_context_factory: lambda: (lambda _conn, _shared: new_context()),
    })
    questions: list[str] = []
    yield TestClient(server_main.app), conn, script, stations_near, questions, day
    server_main.app.dependency_overrides.clear()
    conn.execute("DELETE FROM usage WHERE day = %s", (day,))
    conn.execute("DELETE FROM conversation WHERE conversation_id LIKE 'api-test-%'")
    for q in questions:
        conn.execute("DELETE FROM answer_cache WHERE cache_key = %s", (answer_cache.cache_key(q, None),))


def _matosinhos(conn, stations_near) -> list[int]:
    lat, lon = conn.execute("SELECT ST_Y(geom::geometry), ST_X(geom::geometry) FROM place "
                            "WHERE place_type = 'municipality' AND name = 'Matosinhos'").fetchone()
    return stations_near(lat, lon, 3)


def _answering(sid: int) -> list:
    """Scripted models that search Matosinhos and cite the cheapest station."""
    return _ladder(_model(
        _call("find_cheapest_nearby", place="Matosinhos", fuel="gasóleo", radius_km=10),
        AIMessage(content=f"TYPE: answer\nO mais barato é o {{station:{sid}}}, a {{price:{sid}:2101}}.")))


def _ask(client, questions: list, message: str | None = None, ip: str = "203.0.113.7", **body):
    message = message or f"gasóleo barato em Matosinhos {uuid.uuid4().hex[:8]}"   # unique: no cache hit
    questions.append(message)
    return client.post("/chat", headers={"x-forwarded-for": f"{ip}, 10.0.0.1"},
                       json={"message": message, "conversation_id": f"api-test-{uuid.uuid4().hex[:12]}", **body})


# -----------------------------------------------------------------------------
def test_health(api):
    client, *_ = api
    assert client.get("/health").json() == {"status": "ok"}


def test_an_answer_comes_with_its_stations_for_the_map(api):
    client, conn, script, stations_near, questions, _ = api
    sid = _matosinhos(conn, stations_near)[0]
    script["ladder"] = _answering(sid)
    reply = _ask(client, questions)
    assert reply.status_code == 200
    body = reply.json()
    assert body["type"] == "answer" and "1,919" in body["text"] and not body["cached"]
    (point,) = body["stations"]                                     # only the cited station
    assert point["station_id"] == sid and point["price_eur"] == "1.919"
    assert 36 < point["lat"] < 43 and -10 < point["lon"] < -6         # mainland Portugal
    assert body["route"] is None                                      # not a route question: no line


@pytest.mark.parametrize("body", [
    {"message": "x" * 501, "conversation_id": "api-test-1"},                         # too long
    {"message": "", "conversation_id": "api-test-1"},                                # empty
    {"message": "olá", "conversation_id": "não pode ter espaços"},                   # bad id
    {"message": "olá", "conversation_id": "api-test-1", "location": {"lat": 120, "lon": 0}},
    {"message": "olá", "conversation_id": "api-test-1", "admin": True},              # unknown field
])
def test_bad_requests_are_refused_before_any_model(api, body):
    client, *_ = api                                                 # the models are Broken: never called
    assert client.post("/chat", json=body).status_code == 422


def test_the_ip_limit_then_the_cache_still_answers(api, monkeypatch):
    client, conn, script, stations_near, questions, day = api
    monkeypatch.setattr(server_config, "IP_DAILY_LIMIT", 1)
    sid = _matosinhos(conn, stations_near)[0]
    script["ladder"] = _answering(sid)
    first = _ask(client, questions)
    assert first.status_code == 200

    script["ladder"] = _ladder(Broken(messages=iter([])))
    over = _ask(client, questions)                                   # a new question: no model allowed
    assert over.status_code == 429
    assert over.json() == {"limit": "ip", "message": limits.MESSAGES[limits.Blocked.IP]}

    again = _ask(client, questions, message=questions[0].upper())   # the first question: in the cache
    assert again.status_code == 200 and again.json()["cached"]
    assert again.json()["stations"][0]["station_id"] == sid
    count = conn.execute("SELECT SUM(questions) FROM usage WHERE day = %s", (day,)).fetchone()[0]
    assert count == 1                                                # the cached answer was not counted


def test_the_global_limit_stops_everybody(api, monkeypatch):
    client, conn, script, stations_near, questions, _ = api
    monkeypatch.setattr(server_config, "GLOBAL_DAILY_LIMIT", 1)
    script["ladder"] = _answering(_matosinhos(conn, stations_near)[0])
    assert _ask(client, questions, ip="198.51.100.1").status_code == 200
    other = _ask(client, questions, ip="198.51.100.2")              # someone else
    assert other.status_code == 429 and other.json()["limit"] == "global"


def test_the_ip_is_never_stored(api):
    client, conn, script, stations_near, questions, day = api
    script["ladder"] = _answering(_matosinhos(conn, stations_near)[0])
    _ask(client, questions, ip="192.0.2.55")
    (stored,) = conn.execute("SELECT ip_hash FROM usage WHERE day = %s", (day,)).fetchone()
    assert "192.0.2.55" not in stored and len(stored) == 32
    assert stored == limits.hash_ip("192.0.2.55", day)
    assert limits.hash_ip("192.0.2.55", day + timedelta(days=1)) != stored   # not linkable across days


def test_cors_only_for_the_site(api):
    client, *_ = api
    allowed = server_config.CORS_ORIGINS[0]
    ok = client.options("/chat", headers={"Origin": allowed, "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == allowed
    other = client.options("/chat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in other.headers


def test_an_unexpected_error_says_nothing_internal(api):
    client, *_ = api

    def broken_factory(_conn, _shared):
        raise RuntimeError("password=secret in a stack trace")

    server_main.app.dependency_overrides[server_main.get_context_factory] = lambda: broken_factory
    reply = TestClient(server_main.app, raise_server_exceptions=False).post(
        "/chat", json={"message": "olá", "conversation_id": "api-test-err"})
    assert reply.status_code == 500 and "secret" not in reply.text