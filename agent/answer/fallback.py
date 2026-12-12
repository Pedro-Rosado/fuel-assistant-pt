"""Deterministic fallback (ADR-004, last resort): a fixed Portuguese template filled
from the tool results, with no model text. Used when the model failed validation
twice, so the user always gets a correct, if plain, answer."""

from __future__ import annotations

import re

from agent.answer.evidence import Evidence
from agent.answer.render import FinalAnswer, _place, render
from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, ErseSearchResult,
                                 StationDetails, WorthItResult)
from agent.tools.text import fold

FALLBACK_PASSAGES = 3          # ERSE passages quoted when no model answer passed the validator
PASSAGE_CHARS = 280


def _lines(header: str, rows: list[str]) -> str:
    return header + "\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rows, start=1))


def asked_services(question: str, offered: set[str]) -> list[str]:
    """The DGEG services the question names ("com cafetaria" -> ["Cafetaria"]), among those
    the stations offer. Whole words (a plural "s" allowed), accents and case ignored."""
    q = fold(question or "")
    return sorted(s for s in offered if re.search(rf"\b{re.escape(fold(s))}s?\b", q))


def _with(services: list[str], wanted: list[str]) -> str:
    """', com Cafetaria' or ', sem Cafetaria': the user asked, so every row answers."""
    has = [w for w in wanted if w in services]
    lacks = [w for w in wanted if w not in services]
    parts = ([f"com {', '.join(has)}"] if has else []) + ([f"sem {', '.join(lacks)}"] if lacks else [])
    return f", {'; '.join(parts)}" if parts else ""


def _template(ev: Evidence, question: str = "") -> str:
    """Build tagged text from the most useful result, so it reuses the renderer."""
    if ev.ambiguous:
        return "TYPE: clarification\nEncontrei várias possibilidades. Qual delas querias dizer?"
    if ev.unavailable and not ev.has_data:
        return ("TYPE: unavailable\nNão consegui obter os dados neste momento. "
                "Tenta novamente daqui a pouco.")
    if ev.missing_input and not ev.has_data:
        return "TYPE: clarification\nDe onde partes? Indica uma localidade, um código postal ou partilha a localização."

    # The last result that holds stations decides the template.
    for result in reversed(ev.results):
        if isinstance(result, ErseSearchResult) and result.chunks:
            rows = []
            for chunk in result.chunks[:FALLBACK_PASSAGES]:        # the passages themselves, cut at a word
                text = chunk.text if len(chunk.text) <= PASSAGE_CHARS else \
                    chunk.text[:PASSAGE_CHARS].rsplit(" ", 1)[0] + "…"
                rows.append(f"{text} {{doc:{chunk.chunk_id}}}")
            return "TYPE: answer\n" + _lines("Encontrei isto nos documentos da ERSE:", rows)

        if isinstance(result, WorthItResult) and result.options:
            rows = [f"{{worth:{o.station.station_id}}}." for o in result.options]   # the tag names the station
            ref = result.reference.station_id
            return "TYPE: answer\n" + _lines(
                f"Em comparação com o posto mais próximo, {{station:{ref}}}:", rows)

        if isinstance(result, CheapestOnRouteResult) and result.results:
            # The header repeats what was searched (fuel, from, to), and every row says whether
            # it has the services the user asked for (2026-12-11: "com cafetaria" went unanswered)
            wanted = asked_services(question, {x for s in result.results for x in s.services})
            rows = []
            for s in result.results:
                detour = f", {{detour:{s.station_id}}}" if s.detour_km is not None else ""
                rows.append(f"{{station:{s.station_id}}}: {{price:{s.station_id}:{s.fuel_id}}}, "
                            f"{{distance:{s.station_id}}}{detour}{_with(s.services, wanted)}")
            return "TYPE: answer\n" + _lines(
                f"Os postos mais baratos de {result.fuel_name or 'combustível'} no percurso de "
                f"{_place(result.origin.label)} a {_place(result.destination.label)}:", rows)

        if isinstance(result, CheapestNearbyResult) and result.results:
            rows = [f"{{station:{s.station_id}}}: {{price:{s.station_id}:{s.fuel_id}}}, "
                    f"{{distance:{s.station_id}}}" for s in result.results]
            what = "mais perto de" if result.order == "distance" else "mais baratos perto de"
            fuel = f" com {result.fuel_name}" if result.fuel_name else ""
            return "TYPE: answer\n" + _lines(f"Os postos{fuel} {what} {_place(result.location.label)}:", rows)

        if isinstance(result, StationDetails):
            sid = result.station_id
            prices = "\n".join(f"- {p.fuel_name}: {{price:{sid}:{p.fuel_id}}}" for p in result.prices)
            if sid in ev.open:                            # the user named a time: answer that first
                return f"TYPE: answer\n{{open:{sid}}}."
            return (f"TYPE: answer\n{{station:{sid}}}, {{address:{sid}}}\n"
                    f"Horário {{hours:{sid}}}.\n{{services:{sid}}}.\n{prices}")

    return "TYPE: unavailable\nNão encontrei dados para responder a esta pergunta."


def fallback(ev: Evidence, question: str = "") -> FinalAnswer:
    """The answer from the tool results alone. `question` lets it answer what was asked for
    besides the price (the services: "com cafetaria")."""
    final = render(_template(ev, question), ev)
    final.used_fallback = True
    return final