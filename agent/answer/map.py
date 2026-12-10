"""The stations of an answer, as points for a map (ADR-007).

Only the stations the answer CITES (any tag with their id) are drawn, in the order
they are cited: the map shows what the text talks about, not every station a tool
returned. Coordinates and prices come from the Evidence, like everything the user sees.
"""

from __future__ import annotations

from pydantic import BaseModel

from agent.answer.evidence import Evidence
from agent.answer.validate import TAG

MAX_POINTS = 10                   # the fallback lists every station found; a map needs few


class MapPoint(BaseModel):
    station_id: int
    name: str
    lat: float
    lon: float
    price_eur: str | None = None  # the price the answer cites for this station, exact ("1.919")
    unit: str | None = None       # litre | kg | m3


def _cited(text: str) -> list[int]:
    """Station ids in the order the tags first mention them: every tag starts with one."""
    ids: list[int] = []
    for _, raw in TAG.findall(text):
        first = raw.split(":")[0].strip()
        if first.isdigit() and int(first) not in ids:
            ids.append(int(first))
    return ids


def map_points(model_text: str | None, ev: Evidence) -> list[MapPoint]:
    """The cited stations with coordinates. For the deterministic fallback (no model
    text) every station of the Evidence is shown, as the fallback lists them all."""
    ids = _cited(model_text) if model_text else list(ev.stations)
    cited_prices = {}                                     # station id -> (price, unit) the text cites
    for kind, raw in TAG.findall(model_text or ""):
        parts = raw.split(":")
        if kind == "price" and len(parts) == 2 and all(p.isdigit() for p in parts):
            fact = ev.prices.get((int(parts[0]), int(parts[1])))
            if fact is not None:
                cited_prices.setdefault(int(parts[0]), fact)

    points = []
    for sid in ids:
        station = ev.stations.get(sid, {})
        if station.get("lat") is None or station.get("lon") is None:
            continue                                      # nothing to draw
        fact = cited_prices.get(sid)
        points.append(MapPoint(station_id=sid, name=(station.get("name") or f"posto {sid}").strip(),
                               lat=station["lat"], lon=station["lon"],
                               price_eur=str(fact.price_eur) if fact else None,
                               unit=fact.unit if fact else None))
    return points[:MAX_POINTS]