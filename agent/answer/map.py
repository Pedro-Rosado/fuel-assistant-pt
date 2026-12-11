"""The stations of an answer, as points for a map (ADR-007).

Only the stations the answer CITES (any tag with their id) are drawn, in the order
they are cited: the map shows what the text talks about, not every station a tool
returned. Coordinates and prices come from the Evidence, like everything the user sees,
and only for the fuels the text cites.
"""

from __future__ import annotations

from pydantic import BaseModel

from agent.answer.evidence import Evidence
from agent.answer.render import station_name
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
    """Station ids in the order the tags first mention them: every station tag starts with one.
    {doc:ID} cites an ERSE passage, not a station: its id must never put a station on the map."""
    ids: list[int] = []
    for kind, raw in TAG.findall(text):
        if kind == "doc":
            continue
        first = raw.split(":")[0].strip()
        if first.isdigit() and int(first) not in ids:
            ids.append(int(first))
    return ids


def map_points(model_text: str | None, ev: Evidence) -> list[MapPoint]:
    """The cited stations with coordinates and a price for the map.

    The price of a point is the one the text cites for that station or, when the text
    cites one price for several stations ("quatro postos ao mesmo preço"), that
    station's own price for the same fuel, from the Evidence. For the deterministic
    fallback (no model text) every station of the Evidence is shown."""
    ids = _cited(model_text) if model_text else list(ev.stations)
    fuels: list[int] = []                                 # fuels the text talks about, in order
    for kind, raw in TAG.findall(model_text or ""):
        parts = raw.split(":")
        if kind == "price" and len(parts) == 2 and all(p.isdigit() for p in parts) and int(parts[1]) not in fuels:
            fuels.append(int(parts[1]))

    points = []
    for sid in ids:
        station = ev.stations.get(sid, {})
        if station.get("lat") is None or station.get("lon") is None:
            continue                                      # nothing to draw
        fact = next((ev.prices[(sid, f)] for f in fuels if (sid, f) in ev.prices), None)
        points.append(MapPoint(station_id=sid, name=station_name(ev, sid),   # with the brand, as in the text
                               lat=station["lat"], lon=station["lon"],
                               price_eur=str(fact.price_eur) if fact else None,
                               unit=fact.unit if fact else None))
    return points[:MAX_POINTS]