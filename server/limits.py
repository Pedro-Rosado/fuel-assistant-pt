"""Usage limits of the public API (ADR-007, ADR-008): calls per IP per day, and per day in total.

Two doors, counted apart (column `kind`, db/008_usage_kind.sql):
  * chat  questions on POST /chat that the MODELS answered (a cached answer is free);
  * mcp   tool calls on /mcp (no model: the limits protect DGEG, openrouteservice,
          Nominatim and the embeddings quota instead).
Counted in Neon (table `usage`, db/005_usage.sql), so every serverless instance sees
the same numbers.

Check first, count after answering: two simultaneous requests can both pass the check
at the limit, so a day may end one or two calls over. That is acceptable: the limits
protect quotas of hundreds of calls, not an exact number.
"""

from __future__ import annotations

import hashlib
from datetime import date
from enum import Enum
from typing import Literal

import psycopg

from server import config

Kind = Literal["chat", "mcp"]


class Blocked(str, Enum):
    IP = "ip"                       # this caller reached its daily limit
    GLOBAL = "global"               # everybody together reached the daily limit


MESSAGES = {
    Blocked.IP: "Atingiste o limite de perguntas de hoje. Volta amanhã!",
    Blocked.GLOBAL: "O assistente atingiu o limite diário de perguntas. Volta amanhã!",
}

def daily_limits(kind: Kind) -> tuple[int, int]:
    """(per IP, in total) per day for this door; read at call time (tests change them)."""
    if kind == "mcp":
        return config.MCP_IP_DAILY_LIMIT, config.MCP_GLOBAL_DAILY_LIMIT
    return config.IP_DAILY_LIMIT, config.GLOBAL_DAILY_LIMIT


def hash_ip(ip: str, day: date, salt: str = config.IP_HASH_SALT) -> str:
    """The stored form of an IP: salted, and different every day (the day is in the hash),
    so a row cannot be traced back to an IP nor linked to the same IP on another day."""
    return hashlib.sha256(f"{salt}|{day.isoformat()}|{ip}".encode()).hexdigest()[:32]


_USAGE_SQL = """
    SELECT COALESCE(SUM(questions), 0)                                  AS total,
           COALESCE(SUM(questions) FILTER (WHERE ip_hash = %(ip)s), 0)  AS mine
    FROM usage
    WHERE day = %(day)s
      AND kind = %(kind)s
"""

_RECORD_SQL = """
    INSERT INTO usage (day, kind, ip_hash, questions)
    VALUES (%(day)s, %(kind)s, %(ip)s, 1)
    ON CONFLICT (day, kind, ip_hash) DO UPDATE
    SET questions = usage.questions + 1
"""

# Yesterday is kept (a request that started before midnight); older rows serve nothing.
_PURGE_SQL = "DELETE FROM usage WHERE day < %(day)s - 1"


def blocked(conn: psycopg.Connection, ip_hash: str, day: date, kind: Kind = "chat") -> Blocked | None:
    """Which limit this caller has reached today through this door, if any. The caller's own
    limit is checked first: its message tells them what to do (come back tomorrow) more precisely."""
    per_ip, total_limit = daily_limits(kind)
    total, mine = conn.execute(_USAGE_SQL, {"ip": ip_hash, "day": day, "kind": kind}).fetchone()
    if mine >= per_ip:
        return Blocked.IP
    if total >= total_limit:
        return Blocked.GLOBAL
    return None


def record(conn: psycopg.Connection, ip_hash: str, day: date, kind: Kind = "chat") -> None:
    """Count one call (a model-answered question, or an MCP tool call), and drop old days."""
    conn.execute(_RECORD_SQL, {"ip": ip_hash, "day": day, "kind": kind})
    conn.execute(_PURGE_SQL, {"day": day})
