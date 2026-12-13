"""Renderer (ADR-004): replace tags with the real values and append the sources.

Only call it on text that passed `validate`; every tag then has its fact.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from agent.answer.evidence import Evidence, PriceFact, WorthFact, _num
from agent.tools.schemas import ErseChunk, OpenAt
from agent.answer.validate import PLACEHOLDERS, TAG, split_type
from ingestion.config import LOCAL_TZ

_UNIT = {"litre": "€/l", "kg": "€/kg", "m3": "€/m³"}

SOURCE_DGEG = "Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)."
SOURCE_SNAPSHOT = "Alguns preços são da última recolha diária da DGEG (não confirmados em direto)."
SOURCE_OSM = "Localização: © OpenStreetMap contributors."
SOURCE_ORS = "Distâncias por estrada: © openrouteservice.org by HeiGIT."
SOURCE_STALE = "(pode estar desatualizado: o último relatório semanal da ERSE tem mais de 14 dias)"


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
def station_name(ev: Evidence, sid: int) -> str:
    """The station as people know it: its DGEG name, plus the brand when the name lacks it.
    DGEG names some stations after the company that runs them: "Anibal Antunes Bandeira,LDA"
    is the Galp everybody in Coimbra knows, so it becomes "Anibal Antunes Bandeira,LDA (GALP)"."""
    s = ev.stations.get(sid, {})
    name = (s.get("name") or f"posto {sid}").strip()
    brand = (s.get("brand") or "").strip()
    if brand and brand.lower() not in name.lower() and brand.lower() != "genérico":
        name = f"{name} ({brand})"
    return name


def _station(ev: Evidence, sid: int) -> str:
    return f"**{station_name(ev, sid)}**"


def _price(fact: PriceFact) -> str:
    when = fact.updated_at.astimezone(LOCAL_TZ).strftime("%d/%m às %H:%M")
    unit = _UNIT.get(fact.unit or "", "€")
    return f"**{_num(fact.price_eur, 3)} {unit}** (DGEG, atualizado {when})"


def _detour(km: float, minutes: int | None) -> str:
    text = f"+{_num(km, 1)} km"
    return f"{text}, +{minutes} min de desvio" if minutes is not None else f"{text} de desvio"


def _worth(ev: Evidence, sid: int) -> str:
    """A whole sentence that names the station, says from where and against which station,
    and which values were assumed. Written to stand alone, so the model writes the tag as
    its own sentence ("{worth:ID}.") and cannot break the grammar around it:
    'Compensa ir ao **X**: poupas **3,81 €** líquidos face ao **GALP Y** (o mais perto de ...), ...'"""
    fact = ev.worth[sid]
    o = fact.option
    origin = "de ti" if fact.origin_is_user else f"de {_place(fact.origin_label)}"
    reference = f"**{' '.join(fact.reference_name.split())}**"
    versus = f"face ao {reference} (o mais perto {origin})"
    target = _station(ev, sid)
    if o.worth_it:
        text = (f"Compensa ir ao {target}: poupas **{_num(o.net_eur, 2)} €** líquidos {versus}, "
                f"mais {o.extra_minutes} min de caminho (ida e volta)")
    elif o.savings_eur <= 0:
        # Not cheaper at all: "poupas -4,40 €" (production, 2026-12-11) said nothing sensible.
        # Litres and consumption change nothing here, so they are not mentioned.
        return (f"**Não compensa** ir ao {target}: é mais caro do que o {reference} (o mais perto {origin}), "
                f"por isso não há poupança")
    else:
        text = (f"**Não compensa** ir ao {target} {versus}: poupas {_num(o.savings_eur, 2)} € no preço "
                f"mas gastas {_num(o.fuel_cost_eur, 2)} € no desvio, mais {o.extra_minutes} min (ida e volta)")
    return f"{text}; {_basis(fact)}"


def _place(label: str) -> str:
    """'Viana do Castelo (Viana do Castelo)' -> 'Viana do Castelo': a town is not its own parish."""
    m = re.fullmatch(r"\s*(.+?)\s*\((.+?)\)\s*", label)
    return m.group(1) if m and m.group(1).casefold() == m.group(2).casefold() else label


def _basis(fact: WorthFact) -> str:
    """'contas com 40 l e 6,5 l/100 km (valores assumidos)': assumed values are always named."""
    values = f"{_num(fact.litres, 0)} l e {_num(fact.consumption, 1)} l/100 km"
    assumed = {(True, True): " (valores assumidos)", (True, False): " (litros assumidos)",
               (False, True): " (consumo assumido)", (False, False): ""}
    return f"contas com {values}{assumed[(fact.litres_assumed, fact.consumption_assumed)]}"


def _hours(today: str | None, open_now: bool | None) -> str:
    """Only the fact, no lead-in words: the model writes its own sentence around it."""
    if not today:
        return "horário não indicado na DGEG"
    state = {True: " (aberto agora)", False: " (fechado agora)", None: ""}[open_now]
    hours = today[0].lower() + today[1:]                  # "Aberto 24 horas" fits mid-sentence
    return f"{hours}{state}"


def _at(time: str) -> str:
    """'24:00' -> 'à meia-noite', '12:00' -> 'ao meio-dia', '01:30' -> 'à 01:30', '23:00' -> 'às 23:00'."""
    special = {"24:00": "à meia-noite", "00:00": "à meia-noite", "12:00": "ao meio-dia"}
    return special.get(time) or (f"à {time}" if time.startswith("01:") else f"às {time}")


def _open(ev: Evidence, sid: int) -> str:
    """A whole sentence: yes or no, the station, when, and that day's DGEG hours, e.g.
    'Não, o **GALP X** está fechado hoje à meia-noite (hoje: 07:00-23:00)'. The yes or no
    was computed by code (agent/tools/hours.py); the model only places the tag."""
    o: OpenAt = ev.open[sid]
    station, when = _station(ev, sid), f"{o.day} {_at(o.time)}"
    hours = f"{o.hours[0].lower()}{o.hours[1:]}" if o.hours else None          # "aberto 24 horas"
    day_hours = f" ({o.day}: {hours})" if hours else ""
    if o.state == "open":
        return f"Sim, o {station} está aberto {when}{day_hours}"
    if o.state == "closes":
        return f"O {station} fecha {o.day} precisamente {_at(o.time)}{day_hours}"
    if o.state == "closed":
        return f"Não, o {station} está fechado {when}{day_hours}"
    reason = f"a DGEG indica «{o.hours}»" if o.hours else "a DGEG não indica o horário desse dia"
    return f"Não sei dizer se o {station} está aberto {when}: {reason}"


def _services(items: list[str]) -> str:
    """Only the list, no lead-in: the model writes "Tem {services:ID}" or "Serviços: {services:ID}"."""
    return ", ".join(items) if items else "nenhum serviço registado na DGEG"


def _address(ev: Evidence, sid: int) -> str:
    s = ev.stations[sid]
    return ", ".join(p.strip() for p in (s.get("address"), s.get("locality")) if p and p.strip())


def _doc_label(chunk: ErseChunk) -> str:
    """How a cited ERSE document is named in the sources: title, date, link (ADR-005)."""
    when = "" if chunk.kind == "weekly_report" or not chunk.published_on else \
        f", publicado a {chunk.published_on:%d/%m/%Y}"
    return f"{chunk.title}{when}: {chunk.url}"


def doc_numbers(body: str, ev: Evidence) -> dict[int, int]:
    """chunk_id -> reference number, one number per DOCUMENT, in order of first citation:
    two passages of the same report are both "[1]"."""
    by_document: dict[str, int] = {}
    numbers: dict[int, int] = {}
    for kind, raw in TAG.findall(body):
        if kind == "doc" and int(raw) in ev.docs:
            chunk = ev.docs[int(raw)]
            numbers[chunk.chunk_id] = by_document.setdefault(chunk.url, len(by_document) + 1)
    return numbers


def _replace(ev: Evidence, kind: str, raw: str, refs: dict[int, int] | None = None) -> str:
    ids = [int(a) for a in raw.split(":")]
    sid = ids[0]
    if kind == "doc":
        return f"[{(refs or {}).get(sid, 1)}]"
    if kind == "station":
        return _station(ev, sid)
    if kind == "price":
        return _price(ev.prices[(sid, ids[1])])
    if kind == "distance":
        return ev.distances[sid]
    if kind == "detour":
        return _detour(*ev.detours[sid])
    if kind == "worth":
        return _worth(ev, sid)
    if kind == "hours":
        return _hours(*ev.hours[sid])
    if kind == "open":
        return _open(ev, sid)
    if kind == "services":
        return _services(ev.services[sid])
    return _address(ev, sid)                              # "address"


# ----------------------------------------------------------------------------
def sources_for(ev: Evidence, kinds: set[str]) -> list[str]:
    """Sources for the facts actually SHOWN (`kinds` = tag kinds in the answer).

    The snapshot note only matters if a price is shown; road distances only if a
    distance, detour or worth-it value is shown.
    """
    if not kinds - {"doc"}:                               # no station facts shown -> no DGEG sources
        return []
    sources = [SOURCE_DGEG]
    if "price" in kinds and ev.used_snapshot:
        sources.append(SOURCE_SNAPSHOT)
    if ev.used_osm:
        sources.append(SOURCE_OSM)
    if ev.used_ors and kinds & {"distance", "detour", "worth"}:
        sources.append(SOURCE_ORS)
    return sources


def doc_sources(body: str, ev: Evidence) -> list[str]:
    """'[1] ERSE, relatório semanal ... (07/12 a 13/12/2026): https://...' per cited document."""
    refs = doc_numbers(body, ev)
    lines: dict[int, str] = {}
    for chunk_id, number in refs.items():
        chunk = ev.docs[chunk_id]
        stale = f" {SOURCE_STALE}" if chunk.kind == "weekly_report" and ev.erse_stale else ""
        lines.setdefault(number, f"[{number}] {_doc_label(chunk)}{stale}")
    return [lines[n] for n in sorted(lines)]


# "fica a {distance:ID}" -> "fica a ao km 12,0": the tag value already starts with its
# preposition. Rejecting it cost a model call in most route answers (eval 2026-12-12),
# so the renderer merges the two instead: "fica ao km 12,0".
_DOUBLE_PREPOSITION = re.compile(r"\b([Aa])\s+(ao|aos|à|às)\b")


def _one_preposition(text: str) -> str:
    """'a ao' -> 'ao', 'A às' -> 'Às': the capital of a sentence start is kept."""
    def merge(m: re.Match) -> str:
        word = m.group(2)
        return word[0].upper() + word[1:] if m.group(1) == "A" else word
    return _DOUBLE_PREPOSITION.sub(merge, text)


def fill(body: str, ev: Evidence) -> str:
    """The body with every tag replaced by its value (no TYPE line, no sources)."""
    refs = doc_numbers(body, ev)
    return _one_preposition(TAG.sub(lambda m: _replace(ev, m.group(1), m.group(2), refs), body))


def render(text: str, ev: Evidence) -> FinalAnswer:
    """Turn validated model text into what the user sees."""
    rtype, body = split_type(text)
    rendered = fill(body, ev)
    sources = sources_for(ev, {kind for kind, _ in TAG.findall(body)})
    if sources:
        rendered = f"{rendered}\n\n_{' '.join(sources)}_"
    documents = doc_sources(body, ev)
    if documents:                                         # one line per document: they carry a link
        rendered = f"{rendered}\n\n_Fontes ERSE:_\n" + "\n".join(documents)
        sources = sources + documents
    options = ev.ambiguous if rtype == "clarification" else []
    return FinalAnswer(type=rtype, text=rendered, options=options, sources=sources)


# ----------------------------------------------------------------------------
# Conversation memory (ADR-003)
# ----------------------------------------------------------------------------
FALLBACK_MEMORY = "[resposta automática com os resultados das ferramentas]"


def memory_text(text: str, ev: Evidence) -> str:
    """The answer as the conversation remembers it: station NAMES kept, facts removed.

    "O mais barato é o {station:111}, a {price:111:2101}."
        -> "O mais barato é o PETROPRIX Matosinhos 2, a [preço]."
    The next turn understands "compensa ir lá?" but has no old price to copy, and no
    old id to put in a tag (this turn's evidence would not contain it).
    """
    rtype, body = split_type(text)

    def plain(match) -> str:
        kind, raw = match.group(1), match.group(2)
        if kind == "station":
            return _station(ev, int(raw.split(":")[0])).strip("*")      # name without bold
        return PLACEHOLDERS.get(kind, "[...]")

    return f"TYPE: {rtype}\n{TAG.sub(plain, body)}"