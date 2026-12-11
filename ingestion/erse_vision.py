"""The breakdown chart of the ERSE weekly report, read by a vision model (ADR-005).

Page 6 of the report ("Desagregação do Preço Eficiente") is an image: the share of
taxes, retail, biofuels, logistics and quotes in the Preço Eficiente. It answers the
most common question ("quanto do preço são impostos?"), so it is read every week by a
Gemini model, which gets that one page as a PDF and returns JSON.

A model can misread a number, so its answer is ACCEPTED ONLY IF IT ADDS UP:
  * the five components sum to the total (within 0,003 €/l of rounding),
  * the shares sum to about 100%,
  * the total is the one printed as text on the same page (pdfium reads it).
A reading that fails is dropped and logged; the report is loaded without it.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import re
from decimal import Decimal

import httpx
import pypdfium2 as pdfium
from pydantic import BaseModel, ValidationError

from agent import config as agent_config
from ingestion import config
from ingestion.erse_extract import FUELS, Chunk, pages_text

log = logging.getLogger(__name__)

PAGE_TITLE = "Desagregação do Preço Eficiente"
COMPONENTS = ("Impostos", "Retalho", "Incorporação de biocombustíveis", "Logística e reservas", "Cotação e frete")
SUM_TOLERANCE_EUR = Decimal("0.003")
SHARE_RANGE = (Decimal("99.0"), Decimal("101.0"))
VISION_TIMEOUT_S = 120           # a model that reads a PDF page can take a minute
VISION_ATTEMPTS = 2

PROMPT = (
    "This page of an ERSE report shows, for each of two fuels (Gasolina 95 Simples and Gasóleo Simples), "
    "the total Preço Eficiente in €/l and five components, each with a percentage and a value in €/l: "
    f"{', '.join(COMPONENTS)}. Copy the numbers exactly as printed, as strings with a decimal comma "
    "(for example \"0,980\" and \"51,9\"). Do not compute anything."
)
SCHEMA = {  # Gemini structured output: the model can only answer in this shape
    "type": "OBJECT",
    "properties": {"fuels": {"type": "ARRAY", "items": {
        "type": "OBJECT",
        "properties": {
            "fuel": {"type": "STRING", "enum": ["Gasolina 95 Simples", "Gasóleo Simples"]},
            "total_eur": {"type": "STRING"},
            "components": {"type": "ARRAY", "items": {
                "type": "OBJECT",
                "properties": {"name": {"type": "STRING", "enum": list(COMPONENTS)},
                               "share_pct": {"type": "STRING"}, "eur": {"type": "STRING"}},
                "required": ["name", "share_pct", "eur"]}},
        },
        "required": ["fuel", "total_eur", "components"]}}},
    "required": ["fuels"],
}


class Component(BaseModel):
    name: str
    share_pct: str
    eur: str


class Breakdown(BaseModel):
    fuel: str
    total_eur: str
    components: list[Component]


def _num(text: str) -> Decimal:
    """'0,980' / '9.8' / '51,9%' -> Decimal."""
    return Decimal(text.replace("%", "").replace("€/l", "").strip().replace(",", "."))


def problems(b: Breakdown, printed_total: str | None) -> list[str]:
    """Why a reading cannot be trusted ([] = it adds up)."""
    errors = []
    if sorted(c.name for c in b.components) != sorted(COMPONENTS):
        errors.append(f"components {[c.name for c in b.components]}")
        return errors
    total = _num(b.total_eur)
    parts = sum(_num(c.eur) for c in b.components)
    shares = sum(_num(c.share_pct) for c in b.components)
    if abs(parts - total) > SUM_TOLERANCE_EUR:
        errors.append(f"components sum to {parts}, total is {total}")
    if not SHARE_RANGE[0] <= shares <= SHARE_RANGE[1]:
        errors.append(f"shares sum to {shares}%")
    if printed_total is not None and _num(printed_total) != total:
        errors.append(f"total {total} differs from the {printed_total} printed on the page")
    return errors


def chunk_text(b: Breakdown, period: str) -> Chunk:
    """The breakdown as a sentence with the numbers as printed (decimal comma)."""
    fuel = FUELS[0] if b.fuel.startswith("Gasolina") else FUELS[1]
    by_name = {c.name: c for c in b.components}
    parts = "; ".join(f"{name} {by_name[name].share_pct.replace('.', ',').rstrip('%')}% "
                      f"({by_name[name].eur.replace('.', ',')} €/l)" for name in COMPONENTS)
    text = (f"Desagregação do Preço Eficiente ({fuel}), {period}: total {b.total_eur.replace('.', ',')} €/l. "
            f"{parts}.")
    return Chunk(f"{fuel}: desagregação do Preço Eficiente (impostos, retalho, biocombustíveis, logística, cotação)",
                 text, 6)


def _page_pdf(pdf: bytes, index: int) -> bytes:
    """One page as its own PDF: the model gets only the chart it must read."""
    source = pdfium.PdfDocument(pdf)
    single = pdfium.PdfDocument.new()
    single.import_pages(source, [index])
    buffer = io.BytesIO()
    single.save(buffer)
    return buffer.getvalue()


def _ask(page: bytes, http: httpx.Client) -> list[Breakdown]:
    url = f"{agent_config.GEMINI_BASE_URL}/models/{config.ERSE_VISION_MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"inline_data": {"mime_type": "application/pdf",
                                                 "data": base64.b64encode(page).decode()}},
                                {"text": PROMPT}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                             "responseSchema": SCHEMA},
    }
    for attempt in range(1, VISION_ATTEMPTS + 1):        # a slow or busy model gets one more chance
        try:
            response = http.post(url, json=body, timeout=VISION_TIMEOUT_S,
                                 headers={"x-goog-api-key": agent_config.GEMINI_API_KEY})
            response.raise_for_status()
            break
        except (httpx.TimeoutException, httpx.HTTPStatusError) as exc:
            retryable = isinstance(exc, httpx.TimeoutException) or exc.response.status_code in (429, 500, 503)
            if attempt == VISION_ATTEMPTS or not retryable:
                raise
            log.info("ERSE breakdown: attempt %d failed (%s), trying again", attempt, type(exc).__name__)
    text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    return [Breakdown.model_validate(f) for f in json.loads(text)["fuels"]]


def breakdown_chunks(pdf: bytes, period: str, *, http: httpx.Client | None = None) -> list[Chunk]:
    """Chunks for the fuels whose breakdown adds up; [] if the page or the model fails."""
    if not agent_config.GEMINI_API_KEY:
        log.warning("ERSE breakdown: GEMINI_API_KEY is not set; loading the report without it")
        return []
    pages = pages_text(pdf)
    index = next((i for i, text in enumerate(pages) if PAGE_TITLE in text and "Índice" not in text), None)
    if index is None:
        log.warning("ERSE breakdown: no '%s' page", PAGE_TITLE)
        return []
    printed = re.findall(r"(\d+,\d{3}) €/l", pages[index])          # the two totals, petrol first
    try:
        readings = _ask(_page_pdf(pdf, index), http or httpx.Client())
    except (httpx.HTTPError, KeyError, IndexError, ValueError, ValidationError) as exc:
        log.warning("ERSE breakdown: the vision model failed (%s: %s)", type(exc).__name__, exc)
        return []
    chunks = []
    for reading in readings:
        position = 0 if reading.fuel.startswith("Gasolina") else 1
        errors = problems(reading, printed[position] if len(printed) == 2 else None)
        if errors:
            log.warning("ERSE breakdown of %s rejected: %s", reading.fuel, "; ".join(errors))
            continue
        chunks.append(chunk_text(reading, period))
    return chunks