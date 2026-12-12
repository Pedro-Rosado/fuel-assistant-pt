"""Opening hours at the time the user asks about (ADR-004 tag {open:ID}).

"Está aberta até à meia-noite?" was answered "Sim" by the model for a station open
07:00-23:00 (production, 2026-12-11): the validator checks that the hours shown are
DGEG's, but not a "Sim" or "Não" written around them. So the yes or no is computed
here, by code, from the user's own words, and written by the renderer.

  asked_time("aberta até à meia-noite?")   -> (1440, "24:00")
  asked_day("e no domingo às 9h?", now)    -> ("sunday", "no domingo")
  open_state("07:00-23:00", 1440)          -> "closed"
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Literal

from agent.tools.text import fold

OpenState = Literal["open", "closes", "closed"]

_HOURS = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$")
_CLOCK = re.compile(r"\b([01]?\d|2[0-4])\s*(?:h|:)\s*([0-5]\d)?\b")           # 23h, 23:30, 22h30, 7h
_OF_DAY = re.compile(r"\b(1[0-2]|0?\d)\s*(?:horas?\s*)?da\s*(manha|tarde|noite)\b")  # "9 da noite"
_WEEKDAYS = {"segunda": "na segunda-feira", "terca": "na terça-feira", "quarta": "na quarta-feira",
             "quinta": "na quinta-feira", "sexta": "na sexta-feira"}
_DAY_KEY = {5: "saturday", 6: "sunday"}                                         # Monday..Friday -> "weekdays"


def asked_time(question: str) -> tuple[int, str] | None:
    """(minutes after midnight, "HH:MM") of the time the question names, or None.
    Midnight is 24:00 (the end of the day): "aberta até à meia-noite" asks about the
    end of today, not its start. Bare numbers are not times ("as 3 mais baratas")."""
    q = fold(question or "")
    if re.search(r"\bmeia[\s-]?noite\b", q):
        minute = 24 * 60
    elif re.search(r"\bmeio[\s-]?dia\b", q):
        minute = 12 * 60
    elif match := _OF_DAY.search(q):
        hour = int(match.group(1)) % 12 + (12 if match.group(2) in ("tarde", "noite") else 0)
        minute = hour * 60
    elif match := _CLOCK.search(q):
        minute = int(match.group(1)) * 60 + int(match.group(2) or 0)
        if minute > 24 * 60:
            return None
    else:
        return None
    return minute, f"{minute // 60:02d}:{minute % 60:02d}"


def asked_day(question: str, now: datetime) -> tuple[str, str]:
    """(key of the DGEG hours, phrase) for the day the question names; today by default.
    Keys: weekdays | saturday | sunday | holiday, as in station.opening_hours."""
    q = fold(question or "")
    if re.search(r"\bferiados?\b", q):
        return "holiday", "num feriado"
    if re.search(r"\bsabado\b", q):
        return "saturday", "no sábado"
    if re.search(r"\bdomingo\b", q):
        return "sunday", "no domingo"
    for word, phrase in _WEEKDAYS.items():
        if re.search(rf"\b{word}\b", q):
            return "weekdays", phrase
    if re.search(r"\bamanha\b", q):
        return _DAY_KEY.get((now + timedelta(days=1)).weekday(), "weekdays"), "amanhã"
    return _DAY_KEY.get(now.weekday(), "weekdays"), "hoje"


def open_state(hours: str | None, minute: int) -> OpenState | None:
    """Open at `minute` (0..1440) under `hours` ("Aberto 24 horas" or "HH:MM-HH:MM", also
    overnight)? "closes" when it closes exactly then ("até às 22h" at a 07:00-22:00 station).
    None when DGEG gives no hours or a format we cannot read: unknown, never guessed."""
    if not hours or not hours.strip():
        return None
    if "24" in hours and "hora" in hours.lower():
        return "open"
    match = _HOURS.match(hours)
    if not match:
        return None
    h1, m1, h2, m2 = map(int, match.groups())
    start, end = h1 * 60 + m1, h2 * 60 + m2
    end = 24 * 60 if end == 0 else end                # "07:00-00:00" closes at midnight
    if end > start:
        if minute == end:
            return "closes"
        return "open" if start <= minute < end else "closed"
    t = minute % (24 * 60)                            # overnight, e.g. "22:00-06:00"
    if t == end:
        return "closes"
    return "open" if t >= start or t < end else "closed"