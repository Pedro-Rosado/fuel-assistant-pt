"""ERSE PDFs -> text chunks (ADR-005). Pure: no network, no database.

Two layouts are known, each with its own chunker, because the document's own structure
makes the best chunks (one numbered point, one question, one table):

  * the weekly price-supervision report (9 pages): definitions, the numbered points of
    the "Síntese semanal", the last four weeks' table per fuel, the international
    quotes per fuel. The breakdown chart (page 6) is an image: see erse_vision.py;
  * ERSExplica "20 Perguntas & 20 Respostas": introduction, main conclusions, one
    chunk per question.

Text comes from pypdfium2: of the libraries tried it is the only one that keeps the
reading order of two-column pages and numbers such as "19,7" in one piece (pypdf
returned "19, 7", which the citation check would never match).
Numbers are copied exactly as printed: answers are checked against this text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

import pypdfium2 as pdfium

MONTHS = {"janeiro": 1, "fevereiro": 2, "março": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
          "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}
FUELS = ("Gasolina 95 simples", "Gasóleo simples")
MAX_WORDS = 300               # ~400 tokens: longer chunks are split (ADR-005)
OVERLAP_WORDS = 40


@dataclass
class Chunk:
    heading: str              # what the chunk is about, searchable and shown as context
    text: str
    page: int                 # 1-based page where it starts


@dataclass
class ParsedDocument:
    kind: str                 # weekly_report | explainer | study
    title: str
    published_on: date | None
    period_start: date | None = None
    period_end: date | None = None
    chunks: list[Chunk] = field(default_factory=list)


# -----------------------------------------------------------------------------
# Text (special characters written as escapes: invisible ones get lost when copied)
# -----------------------------------------------------------------------------
def _clean(text: str) -> str:
    """Normalise what the PDF fonts produce, without touching words or numbers."""
    text = text.replace("\r\n", "\n").replace("\ufffe", "-").replace("\u00ad", "")   # soft hyphens
    text = re.sub("[\ue000-\uf8ff]", "\u2022", text)    # private-use bullets of symbol fonts -> "•"
    return text


def pages_text(pdf: bytes) -> list[str]:
    """Clean text of every page, without the page number printed on its first line."""
    doc = pdfium.PdfDocument(pdf)
    pages = []
    for page in doc:
        lines = _clean(page.get_textpage().get_text_range()).split("\n")
        if lines and lines[0].strip().isdigit():
            lines = lines[1:]
        pages.append("\n".join(lines))
    return pages


def _paragraph(lines: list[str]) -> str:
    """PDF lines -> one paragraph (line breaks inside sentences are layout, not meaning).
    A line ending in "-" continues a word or a number: "Portaria n.º 539-" + "A/2026/1"."""
    text = ""
    for line in (line.strip() for line in lines):
        joiner = "" if text.endswith("-") and not text.endswith(" -") else " "
        text = f"{text}{joiner}{line}" if text else line
    return re.sub(r"\s+", " ", text).strip()


def _split_long(chunk: Chunk) -> list[Chunk]:
    """Chunks over MAX_WORDS become overlapping parts with the same heading."""
    words = chunk.text.split()
    if len(words) <= MAX_WORDS:
        return [chunk]
    step = MAX_WORDS - OVERLAP_WORDS
    return [Chunk(f"{chunk.heading} (parte {i + 1})", " ".join(words[start:start + MAX_WORDS]), chunk.page)
            for i, start in enumerate(range(0, len(words) - OVERLAP_WORDS, step))]


def _pt_date(day: str, month: str, year: str) -> date:
    return date(int(year), MONTHS[month.lower()], int(day))


# -----------------------------------------------------------------------------
# Weekly report
# -----------------------------------------------------------------------------
_PERIOD = re.compile(r"(\d{1,2})-(\w+)-(\d{4}) a (\d{1,2})-(\w+)-(\d{4})")
_POINT = re.compile(r"^(\d{1,2})\. ", re.M)
# Lines that are page furniture, not content
_NOISE = {"Síntese semanal", "Síntese semanal (continuação)", "Supervisão dos Preços",
          "Informação sobre a redução do ISP nos postos de abastecimento"}
_WEEK = re.compile(r"(\d{2}-\d{2}-\d{4}) a (\d{2}-\d{2}-\d{4})")
_VALUE = re.compile(r"-?\s?\d+,\d+%?")
_ROWS = {"Preço Eficiente (EUR/l)": "efficient", "Preço de Pórtico (EUR/l)": "posted",
         "Preço com Descontos (EUR/l)": "discounted"}


def _period(first_page: str) -> tuple[date, date]:
    match = _PERIOD.search(first_page)
    if not match:
        raise ValueError("weekly report: no period on the first page")
    d1, m1, y1, d2, m2, y2 = match.groups()
    return _pt_date(d1, m1, y1), _pt_date(d2, m2, y2)


def _definitions(pages: list[str]) -> Chunk:
    """Page 2, after the table of contents: what the three prices mean."""
    text = pages[1]
    start = text.find("O Preço Eficiente é um preço médio semanal")
    return Chunk("Definições: Preço Eficiente, Preço com Descontos e Preço de Pórtico",
                 _paragraph(text[start:].split("\n")), 2)


def _synthesis_points(pages: list[str]) -> list[Chunk]:
    """The numbered points of the 'Síntese semanal' (pages 3-5), in number order.
    The PDF puts point 11 before point 10 on page 5: the number decides the order."""
    found: dict[int, Chunk] = {}
    for page_no in (3, 4, 5):
        lines = [line for line in pages[page_no - 1].split("\n")
                 if line.strip() not in _NOISE and not line.strip().isdigit()]
        text = "\n".join(lines)
        starts = list(_POINT.finditer(text))
        for i, match in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
            number = int(match.group(1))
            found[number] = Chunk(f"Síntese semanal, ponto {number}", _paragraph(text[match.start():end].split("\n")),
                                  page_no)
    return [found[n] for n in sorted(found)]


def _row_values(text: str, label: str, occurrence: int = 0) -> list[str]:
    """The values printed after a row label ("- 4,9" -> "-4,9")."""
    lines = [line for line in text.split("\n") if line.startswith(label)]
    if len(lines) <= occurrence:
        return []
    return [v.replace(" ", "") for v in _VALUE.findall(lines[occurrence][len(label):])]


def _history(pages: list[str]) -> list[Chunk]:
    """The 'last four weeks' table of each fuel (pages 7 and 8), one line per week."""
    chunks = []
    for page_no, fuel in ((7, FUELS[0]), (8, FUELS[1])):
        text = pages[page_no - 1]
        weeks = _WEEK.findall(text)
        rows = {key: _row_values(text, label) for label, key in _ROWS.items()}
        gap_cents = [_row_values(text, "Desvio ao Preço Eficiente (cênt/l)", k) for k in (0, 1)]
        gap_pct = [_row_values(text, "(%)", k) for k in (0, 1)]
        if not weeks or any(len(v) != len(weeks) for v in rows.values()):
            raise ValueError(f"weekly report: the {fuel} table on page {page_no} changed layout")
        lines = []
        for i, (start, end) in enumerate(weeks):
            lines.append(
                f"Semana de {start} a {end}: Preço Eficiente {rows['efficient'][i]} €/l; "
                f"Preço de Pórtico {rows['posted'][i]} €/l (desvio ao Preço Eficiente de {gap_cents[0][i]} cênt/l, "
                f"{gap_pct[0][i]}); Preço com Descontos {rows['discounted'][i]} €/l "
                f"(desvio ao Preço Eficiente de {gap_cents[1][i]} cênt/l, {gap_pct[1][i]}).")
        chunks.append(Chunk(f"{fuel}: Preço Eficiente, Preço de Pórtico e Preço com Descontos, últimas quatro semanas",
                            "\n".join(lines), page_no))
    return chunks


def _quotes(pages: list[str]) -> list[Chunk]:
    """International quotes plus freight (page 9): two lists, petrol then diesel."""
    text = pages[8]
    rows = re.findall(r"^(\d{2}-\d{2}-\d{4}(?: a \d{2}-\d{2}-\d{4})?) (\d+,\d+)$", text, re.M)
    notes = re.findall(r"^[ab] (Cotação internacional.+?Argus\.)", text, re.M | re.S)
    half = len(rows) // 2
    if not rows or len(rows) % 2 or len(notes) != 2:
        raise ValueError("weekly report: the international quotes page changed layout")
    chunks = []
    for fuel, part, note in ((FUELS[0], rows[:half], notes[0]), (FUELS[1], rows[half:], notes[1])):
        lines = [f"{period}: {value} €/l" for period, value in part]
        chunks.append(Chunk(f"{fuel}: cotação internacional e frete marítimo (€/l)",
                            "\n".join(lines) + "\n" + _paragraph(note.split("\n")), 9))
    return chunks


def weekly_report(pdf: bytes) -> ParsedDocument:
    """Every text chunk of a weekly report (the breakdown chart is added by erse_vision)."""
    pages = pages_text(pdf)
    start, end = _period(pages[0])
    chunks = [_definitions(pages), *_synthesis_points(pages), *_history(pages), *_quotes(pages)]
    title = f"ERSE, relatório semanal de supervisão dos preços ({start:%d/%m} a {end:%d/%m/%Y})"
    return ParsedDocument("weekly_report", title, published_on=start, period_start=start, period_end=end,
                          chunks=[part for c in chunks for part in _split_long(c)])


# -----------------------------------------------------------------------------
# ERSExplica "20 Perguntas & 20 Respostas"
# -----------------------------------------------------------------------------
_QUESTION = re.compile(r"^(\d{2}) \| (.+)$", re.M)
_SECTION = re.compile(r"^[A-C]\. .+$", re.M)                   # "B. O que mostra o estudo"
_SIGNED = re.compile(r"Lisboa, (\d{1,2}) de (\w+) de (\d{4})")
_TAIL = "MAIS INFORMAÇÃO"                                       # links block after question 20


def explainer(pdf: bytes, supplements: dict[int, str] | None = None) -> ParsedDocument:
    """Introduction, main conclusions and one chunk per question.

    `supplements` replaces the text of answers printed as an image (question 01's table
    of price components) with a hand transcription from data/erse/, reviewed by a person.
    """
    pages = pages_text(pdf)
    signed = _SIGNED.search(pages[-1])
    published = _pt_date(*signed.groups()) if signed else None

    intro_lines = pages[0].split("\n")
    intro = _paragraph(intro_lines[intro_lines.index(next(x for x in intro_lines if x.startswith("A ERSE"))):])
    chunks = [Chunk("Introdução: objetivo e período do estudo da ERSE", intro, 1)]

    conclusions = pages[1].split("Principais conclusões do estudo:", 1)[-1]
    starts = list(_POINT.finditer(conclusions))
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(conclusions)
        chunks.append(Chunk(f"Principais conclusões do estudo, {match.group(1)}",
                            _paragraph(conclusions[match.start():end].split("\n")), 2))

    # Questions: the text of pages 3+ joined, remembering where each page starts
    body, page_at = "", []
    for page_no, text in enumerate(pages[2:], start=3):
        page_at.append((len(body), page_no))
        body += _SECTION.sub("", text) + "\n"
    body = body.split(_TAIL, 1)[0]
    found = list(_QUESTION.finditer(body))
    for i, match in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(body)
        lines = body[match.end():end].strip("\n").split("\n")
        question = match.group(2).strip()
        while not question.endswith("?") and lines:                # the question wraps to a second line
            question = f"{question} {lines.pop(0).strip()}"
        number = int(match.group(1))
        answer = _paragraph(lines)
        if supplements and number in supplements:          # the transcription includes the printed lead
            answer = _paragraph(supplements[number].split("\n"))
        page = max(p for offset, p in page_at if offset <= match.start())
        chunks.append(Chunk(f"Pergunta {number:02d}: {question}", answer, page))

    title = "ERSExplica: 20 Perguntas & 20 Respostas sobre a formação e evolução dos preços dos combustíveis"
    return ParsedDocument("explainer", title, published_on=published,
                          chunks=[part for c in chunks for part in _split_long(c)])