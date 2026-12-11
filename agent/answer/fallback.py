"""Deterministic fallback (ADR-004, last resort): a fixed Portuguese template filled
from the tool results, with no model text. Used when the model failed validation
twice, so the user always gets a correct, if plain, answer."""

from __future__ import annotations

from agent.answer.evidence import Evidence
from agent.answer.render import FinalAnswer, render
from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, ErseSearchResult,
                                 StationDetails, WorthItResult)

FALLBACK_PASSAGES = 3          # ERSE passages quoted when no model answer passed the validator
PASSAGE_CHARS = 280


def _lines(header: str, rows: list[str]) -> str:
    return header + "\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rows, start=1))


def _template(ev: Evidence) -> str:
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
            rows = []
            for s in result.results:
                detour = f", {{detour:{s.station_id}}}" if s.detour_km is not None else ""
                rows.append(f"{{station:{s.station_id}}}: {{price:{s.station_id}:{s.fuel_id}}}, "
                            f"{{distance:{s.station_id}}}{detour}")
            return "TYPE: answer\n" + _lines(
                f"Os postos mais baratos a caminho de {result.destination.label}:", rows)

        if isinstance(result, CheapestNearbyResult) and result.results:
            rows = [f"{{station:{s.station_id}}}: {{price:{s.station_id}:{s.fuel_id}}}, "
                    f"{{distance:{s.station_id}}}" for s in result.results]
            what = "mais perto de" if result.order == "distance" else "mais baratos perto de"
            return "TYPE: answer\n" + _lines(f"Os postos {what} {result.location.label}:", rows)

        if isinstance(result, StationDetails):
            sid = result.station_id
            prices = "\n".join(f"- {p.fuel_name}: {{price:{sid}:{p.fuel_id}}}" for p in result.prices)
            return (f"TYPE: answer\n{{station:{sid}}}, {{address:{sid}}}\n"
                    f"Horário {{hours:{sid}}}.\n{{services:{sid}}}.\n{prices}")

    return "TYPE: unavailable\nNão encontrei dados para responder a esta pergunta."


def fallback(ev: Evidence) -> FinalAnswer:
    final = render(_template(ev), ev)
    final.used_fallback = True
    return final