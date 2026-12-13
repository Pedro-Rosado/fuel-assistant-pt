"""Open at the time the user asks about (agent/tools/hours.py, tag {open:ID}).

Production, 2026-12-11: "está aberta até à meia-noite?" got "Sim, está aberta até à
meia-noite. 07:00-23:00". The yes or no is now computed by code and written by the
renderer; the model only places {open:ID}. No database.
"""

from datetime import date, datetime
from decimal import Decimal

import pytest

import agent.agent_tools as tools
from agent.agent_tools import AgentContext
from agent.answer import Evidence, render, validate
from agent.answer.fallback import fallback
from agent.tools.hours import asked_day, asked_time, open_state
from agent.tools.schemas import FindStationResult, FuelPrice, OpenAt, StationDetails, StationSummary
from ingestion.config import LOCAL_TZ

FRIDAY = datetime(2026, 12, 11, 17, 30, tzinfo=LOCAL_TZ)


# -----------------------------------------------------------------------------
# The time and the day, from the user's own words
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("question, expected", [
    ("está aberta até à meia-noite?", (1440, "24:00")),     # midnight = end of the day
    ("está aberta à meia noite?", (1440, "24:00")),
    ("e às 23h?", (1380, "23:00")),
    ("abre às 7:30?", (450, "07:30")),
    ("está aberto às 22h30", (1350, "22:30")),
    ("às 9 da noite ainda está aberto?", (1260, "21:00")),
    ("e ao meio-dia?", (720, "12:00")),
])
def test_the_time_the_user_names(question, expected):
    assert asked_time(question) == expected


@pytest.mark.parametrize("question", ["dá-me as 3 mais baratas", "de 3030-183 até à Maia", "a 1,869 €",
                                      "está aberta?", "qual é o horário"])
def test_no_time_no_answer(question):
    assert asked_time(question) is None


def test_the_day_the_user_names():
    assert asked_day("está aberta até à meia-noite?", FRIDAY) == ("weekdays", "hoje")
    assert asked_day("e amanhã às 9h?", FRIDAY) == ("saturday", "amanhã")     # Friday -> Saturday
    assert asked_day("no domingo abre às 8h?", FRIDAY) == ("sunday", "no domingo")
    assert asked_day("e na segunda às 7h?", FRIDAY) == ("weekdays", "na segunda-feira")
    assert asked_day("num feriado às 10h?", FRIDAY) == ("holiday", "num feriado")


@pytest.mark.parametrize("hours, minute, state", [
    ("07:00-23:00", 1440, "closed"),            # the production case: closes at 23:00
    ("07:00-23:00", 1380, "closes"),            # "até às 23h": it closes exactly then
    ("07:00-23:00", 600, "open"),
    ("07:00-23:00", 360, "closed"),             # before opening
    ("07:00-00:00", 1440, "closes"),            # closes at midnight
    ("Aberto 24 horas", 1440, "open"),
    ("22:00-06:00", 1440, "open"),              # overnight
    ("22:00-06:00", 360, "closes"),
    ("22:00-06:00", 720, "closed"),
    ("Encerrado", 600, None),                   # unreadable: unknown, never guessed
    (None, 600, None),
])
def test_open_state(hours, minute, state):
    assert open_state(hours, minute) == state


# -----------------------------------------------------------------------------
# The sentence, the validator and the fallback
# -----------------------------------------------------------------------------
def _evidence(state: str | None, hours: str | None = "07:00-23:00") -> Evidence:
    ev = Evidence()
    ev.add(StationDetails(station_id=5, name="PRIO Póvoa do Varzim", brand="PRIO", station_type="Outro",
                          usage="Pública", address="Rua A", locality="Póvoa de Varzim", postal_code="4490-000",
                          municipality="Póvoa de Varzim", district="Porto", lat=41.38, lon=-8.76,
                          opening_hours={"weekdays": hours}, hours_today=hours, open_now=True,
                          open_at=OpenAt(time="24:00", day="hoje", hours=hours, state=state),
                          services=["Cafetaria"], payment_methods=[],
                          prices=[FuelPrice(fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                            price_eur=Decimal("1.859"), dgeg_updated_at=FRIDAY,
                                            source="database_snapshot")],
                          details_as_of=date(2026, 12, 11)))
    return ev


def test_the_production_case_says_no():
    final = render("TYPE: answer\n{open:5}.", _evidence("closed"))
    assert "Não, o **PRIO Póvoa do Varzim** está fechado hoje à meia-noite (hoje: 07:00-23:00)." in final.text


def test_yes_closes_exactly_and_unknown():
    assert "Sim, o **PRIO Póvoa do Varzim** está aberto hoje à meia-noite (hoje: aberto 24 horas)" in \
        render("TYPE: answer\n{open:5}.", _evidence("open", "Aberto 24 horas")).text
    assert "fecha hoje precisamente à meia-noite (hoje: 07:00-00:00)" in \
        render("TYPE: answer\n{open:5}.", _evidence("closes", "07:00-00:00")).text
    assert "Não sei dizer se o **PRIO Póvoa do Varzim** está aberto hoje à meia-noite: a DGEG indica «Encerrado»" in \
        render("TYPE: answer\n{open:5}.", _evidence(None, "Encerrado")).text


def test_the_model_cannot_answer_yes_or_no_itself():
    ev = _evidence("closed")
    errors = validate("TYPE: answer\nSim, está aberta até à meia-noite. {hours:5}", ev)
    assert any("{open:5}" in e for e in errors)
    assert validate("TYPE: answer\n{open:5}.", ev) == []


def test_the_fallback_answers_the_time_first():
    assert fallback(_evidence("closed"), "está aberta até à meia-noite?").text.startswith("Não, o **PRIO")


def test_the_tool_tells_the_model_to_use_the_tag(monkeypatch):
    station = StationSummary(station_id=5, name="PRIO Póvoa do Varzim", brand="PRIO", municipality="Póvoa de Varzim",
                             locality=None, address=None, district="Porto", lat=41.38, lon=-8.76, score=1.0)
    monkeypatch.setattr(tools, "find_station", lambda *a, **k: FindStationResult(status="found", query="x",
                                                                                 station=station))
    card = _evidence("closed").results[0]
    seen = {}
    monkeypatch.setattr(tools, "station_details", lambda *a, **k: seen.update(k) or card)
    ctx = AgentContext(conn=None, question="está aberta até à meia-noite?")

    reply = tools.run_station_info(ctx, "PRIO Póvoa do Varzim", None, None)

    assert seen["question"] == "está aberta até à meia-noite?"      # the user's words reach the tool
    assert "{open:5}" in reply["next"]


def test_the_open_sentence_stands_alone():
    from agent.answer.style import style_errors
    ev = _evidence("closed")
    assert any("write it alone" in e for e in style_errors("TYPE: answer\nO posto: {open:5} hoje.", ev))
    assert style_errors("TYPE: answer\n{open:5}.", ev) == []


def test_open_without_a_time_points_to_hours():
    # eval 2026-12-12: "a que horas fecha a BP da Circunvalacao?" got {open:ID} twice, then the fallback
    ev = _evidence("closed")
    ev.open.clear()                                                   # no time in the question
    errors = validate("TYPE: answer\nO {station:5} fecha \u00e0s {open:5}.", ev)
    assert any("use {hours:5}" in e for e in errors)
