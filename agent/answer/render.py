"""Renderer (ADR-004): replace tags with the real values and append the sources.

Only call it on text that passed `validate`; every tag then has its fact.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from agent.answer.evidence import Evidence, PriceFact, WorthFact, _num
from agent.answer.validate import TAG, split_type
from agent import config
from ingestion.config import LOCAL_TZ

_UNIT = {"litre": "€/l", "kg": "€/kg", "m3": "€/m³"}

SOURCE_DGEG = "Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)."
SOURCE_SNAPSHOT = "Alguns preços são da última recolha diária da DGEG (não confirmados em direto)."
SOURCE_OSM = "Localização: © OpenStreetMap contributors."
SOURCE_ORS = "Distâncias por estrada: © openrouteservice.org by HeiGIT."


@dataclass
class FinalAnswer:
    """What the user sees."""

    type: str                                            # answer | clarification | refusal | unavailable
    text: str                                            # rendered, Markdown
    options: list[str] = field(default_factory=list)     # clarification buttons
    sources: list[str] = field(default_factory=list)
    used_fallback: bool = False


# ----------------------------------------------------------------------------
# One formatter per tag
# ----------------------------------------------------------------------------
def _station(ev: Evidence, sid: int) -> str:
    s = ev.stations[sid]
    name = (s.get("name") or f"posto {sid}").strip()
    brand = (s.get("brand") or "").strip()
    if brand and brand.lower() not in name.lower() and brand.lower() != "genérico":
        name = f"{name} ({brand})"
    return f"**{name}**"


def _price(fact: PriceFact) -> str:
    when = fact.updated_at.astimezone(LOCAL_TZ).strftime("%d/%m às %H:%M")
    unit = _UNIT.get(fact.unit or "", "€")
    return f"**{_num(fact.price_eur, 3)} {unit}** (DGEG, atualizado {when})"


def _detour(km: float, minutes: int | None) -> str:
    text = f"+{_num(km, 1)} km"
    return f"{text}, +{minutes} min de desvio" if minutes is not None else f"{text} de desvio"


def _worth(fact: WorthFact) -> str:
    o = fact.option
    assumed = (fact.litres == config.DEFAULT_LITRES or fact.consumption == config.DEFAULT_CONSUMPTION_L_100KM)
    basis = f"{_num(fact.litres, 0)} l, {_num(fact.consumption, 1)} l/100 km{' assumidos' if assumed else ''}"
    if o.worth_it:
        return (f"poupas **{_num(o.net_eur, 2)} €** líquidos ({basis}), "
                f"mais {o.extra_minutes} min de caminho (ida e volta)")
    return (f"**não compensa**: poupas {_num(o.savings_eur, 2)} € no preço mas gastas "
            f"{_num(o.fuel_cost_eur, 2)} € no desvio ({basis}), mais {o.extra_minutes} min")


def _hours(today: str | None, open_now: bool | None) -> str:
    """Only the fact, no lead-in words: the model writes its own sentence around it."""
    if not today:
        return "horário não indicado na DGEG"
    state = {True: " (aberto agora)", False: " (fechado agora)", None: ""}[open_now]
    hours = today[0].lower() + today[1:]                  # "Aberto 24 horas" fits mid-sentence
    return f"{hours}{state}"

def _services(items: list[str]) -> str:
    return ("serviços registados na DGEG: " + ", ".join(items)) if items else "sem serviços registados na DGEG"


def _address(ev: Evidence, sid: int) -> str:
    s = ev.stations[sid]
    return ", ".join(p.strip() for p in (s.get("address"), s.get("locality")) if p and p.strip())


def _replace(ev: Evidence, kind: str, raw: str) -> str:
    ids = [int(a) for a in raw.split(":")]
    sid = ids[0]
    if kind == "station":
        return _station(ev, sid)
    if kind == "price":
        return _price(ev.prices[(sid, ids[1])])
    if kind == "distance":
        return ev.distances[sid]
    if kind == "detour":
        return _detour(*ev.detours[sid])
    if kind == "worth":
        return _worth(ev.worth[sid])
    if kind == "hours":
        return _hours(*ev.hours[sid])
    if kind == "services":
        return _services(ev.services[sid])
    return _address(ev, sid)                              # "address"


# ----------------------------------------------------------------------------
def sources_for(ev: Evidence, kinds: set[str]) -> list[str]:
    """Sources for the facts actually SHOWN (`kinds` = tag kinds in the answer).

    The snapshot note only matters if a price is shown; road distances only if a
    distance, detour or worth-it value is shown.
    """
    if not kinds:                                         # no facts shown -> no sources
        return []
    sources = [SOURCE_DGEG]
    if "price" in kinds and ev.used_snapshot:
        sources.append(SOURCE_SNAPSHOT)
    if ev.used_osm:
        sources.append(SOURCE_OSM)
    if ev.used_ors and kinds & {"distance", "detour", "worth"}:
        sources.append(SOURCE_ORS)
    return sources


def render(text: str, ev: Evidence) -> FinalAnswer:
    """Turn validated model text into what the user sees."""
    rtype, body = split_type(text)
    rendered = TAG.sub(lambda m: _replace(ev, m.group(1), m.group(2)), body)
    sources = sources_for(ev, {kind for kind, _ in TAG.findall(body)})
    if sources:
        rendered = f"{rendered}\n\n_{' '.join(sources)}_"
    options = ev.ambiguous if rtype == "clarification" else []
    return FinalAnswer(type=rtype, text=rendered, options=options, sources=sources)