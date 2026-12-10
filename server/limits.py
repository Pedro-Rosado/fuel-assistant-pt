"""Usage limits of the public API (ADR-007): questions per IP per day, and per day in total.

Counted in Neon (table `usage`, db/005_usage.sql), so every serverless instance sees
the same numbers. Only questions the MODELS answer are counted: a cached answer costs
no quota, so it is free for the user too.

Check first, count after answering: two simultaneous requests can both pass the check
at the limit, so a day may end one or two questions over. That is acceptable: the
limits protect quotas of hundreds of calls, not an exact number.
"""

from __future__ import annotations

import hashlib
from datetime import date
from enum import Enum

import psycopg

from server import config


class Blocked(str, Enum):
    IP = "ip"                       # this user asked IP_DAILY_LIMIT questions today
    GLOBAL = "global"               # everybody together asked GLOBAL_DAILY_LIMIT


MESSAGES = {
    Blocked.IP: "Atingiste o limite de perguntas de hoje. Volta amanhã!",
    Blocked.GLOBAL: "O assistente atingiu o limite diário de perguntas. Volta amanhã!",
}


def hash_ip(ip: str, day: date, salt: str = config.IP_HASH_SALT) -> str:
    """The stored form of an IP: salted, and different every day (the day is in the hash),
    so a row cannot be traced back to an IP nor linked to the same IP on another day."""
    return hashlib.sha256(f"{salt}|{day.isoformat()}|{ip}".encode()).hexdigest()[:32]


_USAGE_SQL = """
    SELECT COALESCE(SUM(questions), 0)                                  AS total,
           COALESCE(SUM(questions) FILTER (WHERE ip_hash = %(ip)s), 0)  AS mine
    FROM usage
    WHERE day = %(day)s
"""

_RECORD_SQL = """
    INSERT INTO usage (day, ip_hash, questions)
    VALUES (%(day)s, %(ip)s, 1)
    ON CONFLICT (day, ip_hash) DO UPDATE
    SET questions = usage.questions + 1
"""

# Yesterday is kept (a request that started before midnight); older rows serve nothing.
_PURGE_SQL = "DELETE FROM usage WHERE day < %(day)s - 1"


def blocked(conn: psycopg.Connection, ip_hash: str, day: date) -> Blocked | None:
    """Which limit this user has reached today, if any. The user's own limit is checked
    first: its message tells them what to do (come back tomorrow) more precisely."""
    total, mine = conn.execute(_USAGE_SQL, {"ip": ip_hash, "day": day}).fetchone()
    if mine >= config.IP_DAILY_LIMIT:
        return Blocked.IP
    if total >= config.GLOBAL_DAILY_LIMIT:
        return Blocked.GLOBAL
    return None


def record(conn: psycopg.Connection, ip_hash: str, day: date) -> None:
    """Count one question answered by the models, and drop the old days."""
    conn.execute(_RECORD_SQL, {"ip": ip_hash, "day": day})
    conn.execute(_PURGE_SQL, {"day": day})