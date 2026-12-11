"""Load ERSE documents for retrieval (ADR-005).

    python -m ingestion.erse                                   # the latest weekly report (GitHub Actions, Mondays)
    python -m ingestion.erse --url <pdf> --kind explainer      # a stable document, by hand
    python -m ingestion.erse --file relatorio.pdf --kind weekly_report --url <where it came from>
    python -m ingestion.erse --file relatorio.pdf --dry-run    # print the chunks; no database, no API

Steps for one PDF:
  1. download (or read) it and hash it: a PDF already loaded is skipped;
  2. extract text chunks (erse_extract), plus the breakdown chart read by a vision
     model and accepted only if it adds up (erse_vision, weekly report only);
  3. embed every chunk (Gemini, RETRIEVAL_DOCUMENT). If embeddings fail the chunks are
     still loaded, without vectors: full-text search still finds them;
  4. in ONE transaction: insert the document and its chunks and, for a weekly report,
     mark the previous one superseded (only the latest is searched);
  5. keep the PDF in the Hugging Face raw layer (best effort: a failure is logged, the
     document stays loaded).
Exit code 1 on any failure, so GitHub Actions sends an email.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urljoin

from agent import config as agent_config    # first: .env (local runs) and truststore (agent/__init__)

import httpx
import psycopg

from agent.embeddings import EmbeddingError, embed
from ingestion import config, raw_store
from ingestion.erse_extract import ParsedDocument, explainer, weekly_report
from ingestion.erse_vision import breakdown_chunks

log = logging.getLogger(__name__)

# The weekly reports are links such as /media/paznuetu/relatório-semanal-07dez-13dez.pdf
# (sometimes percent-encoded). The page lists them newest first.
_REPORT_LINK = re.compile(r'href="([^"]*relat(?:ó|%C3%B3|o)rio-semanal[^"]*\.pdf)"', re.IGNORECASE)


def latest_report_url(listing_html: str) -> str:
    """The first weekly-report link of the ERSE listing page (the newest one)."""
    match = _REPORT_LINK.search(listing_html)
    if not match:
        raise RuntimeError("ERSE listing page: no 'relatório-semanal' PDF link (did the page change?)")
    return urljoin(config.ERSE_BASE_URL, match.group(1))


def _get(url: str, http: httpx.Client) -> httpx.Response:
    response = http.get(url, timeout=60, follow_redirects=True, headers={"User-Agent": config.USER_AGENT})
    response.raise_for_status()
    return response


def _supplements() -> dict[int, str]:
    """Hand transcriptions of answers printed as images: data/erse/ersexplica_qNN.md."""
    found = {}
    for path in Path(config.ERSE_DATA_DIR).glob("ersexplica_q*.md"):
        found[int(path.stem.removeprefix("ersexplica_q"))] = path.read_text(encoding="utf-8")
    if not found:   # question 01 would be loaded with its lead sentence only
        log.warning("No transcriptions in %s: answers printed as images stay incomplete", config.ERSE_DATA_DIR)
    return found


def parse(pdf: bytes, kind: str, *, vision: bool = True, http: httpx.Client | None = None) -> ParsedDocument:
    """PDF -> document with every chunk (text chunks + the breakdown chart, if it adds up)."""
    if kind == "weekly_report":
        doc = weekly_report(pdf)
        if vision:
            period = f"semana de {doc.period_start:%d-%m-%Y} a {doc.period_end:%d-%m-%Y}"
            doc.chunks += breakdown_chunks(pdf, period, http=http)
        return doc
    if kind == "explainer":
        return explainer(pdf, _supplements())
    raise ValueError(f"no chunker for kind '{kind}' yet")


def _vector(values: list[float] | None) -> str | None:
    """pgvector text format: '[0.1,0.2,...]' (no extra Python package needed)."""
    return None if values is None else "[" + ",".join(f"{v:.7f}" for v in values) + "]"


def already_loaded(conn: psycopg.Connection, sha256: str) -> bool:
    return conn.execute("SELECT 1 FROM erse_document WHERE sha256 = %s", (sha256,)).fetchone() is not None


def store(conn: psycopg.Connection, doc: ParsedDocument, url: str, sha256: str,
          vectors: list[list[float]] | None) -> int:
    """Insert the document and its chunks in one transaction; returns doc_id."""
    with conn.transaction():
        doc_id = conn.execute(
            """
            INSERT INTO erse_document (kind, title, url, published_on, period_start, period_end, sha256)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING doc_id
            """, (doc.kind, doc.title, url, doc.published_on, doc.period_start, doc.period_end, sha256),
        ).fetchone()[0]
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO erse_chunk (doc_id, ordinal, heading, page, text, embedding)
                VALUES (%s, %s, %s, %s, %s, %s::vector)
                """,
                [(doc_id, i, c.heading, c.page, c.text, _vector(vectors[i] if vectors else None))
                 for i, c in enumerate(doc.chunks)])
        if doc.kind == "weekly_report":          # only the newest week is searchable
            conn.execute("UPDATE erse_document SET superseded = true WHERE kind = 'weekly_report' AND doc_id <> %s",
                         (doc_id,))
    return doc_id


def ingest(conn: psycopg.Connection, pdf: bytes, url: str, kind: str, *,
           http: httpx.Client | None = None, vision: bool = True) -> int | None:
    """Load one PDF; None when it was already loaded."""
    sha256 = hashlib.sha256(pdf).hexdigest()
    if already_loaded(conn, sha256):
        log.info("Already loaded (sha256 %s): nothing to do", sha256[:12])
        return None
    doc = parse(pdf, kind, vision=vision, http=http)
    texts = [f"{doc.title}\n{c.heading}\n{c.text}" for c in doc.chunks]   # the title gives the date context
    try:
        vectors = embed(texts, "RETRIEVAL_DOCUMENT", http=http)
    except EmbeddingError as exc:
        log.warning("Embeddings failed (%s): loading without vectors, full-text only", exc)
        vectors = None
    doc_id = store(conn, doc, url, sha256, vectors)
    try:                                           # a copy for reproducibility: never undoes the load
        raw_store.upload_document(kind, unquote(url.rsplit("/", 1)[-1]) or "document.pdf", sha256, pdf)
    except Exception as exc:  # noqa: BLE001
        log.warning("The PDF is loaded, but its copy in the raw layer failed (%s: %s)", type(exc).__name__, exc)
    log.info("Loaded '%s': doc_id %s, %d chunks%s", doc.title, doc_id, len(doc.chunks),
             "" if vectors else " (no vectors)")
    return doc_id


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Load an ERSE document for retrieval (ADR-005).")
    parser.add_argument("--kind", default="weekly_report", choices=["weekly_report", "explainer"])
    parser.add_argument("--url", help="PDF address (default: the latest weekly report on the ERSE site)")
    parser.add_argument("--file", help="read the PDF from disk instead of downloading it")
    parser.add_argument("--dry-run", action="store_true", help="print the chunks; no database, no embeddings")
    parser.add_argument("--no-vision", action="store_true", help="skip the breakdown chart (no model call)")
    args = parser.parse_args()

    try:
        with httpx.Client() as http:
            if args.file:
                pdf = Path(args.file).read_bytes()
                url = args.url or Path(args.file).name
            else:
                url = args.url or latest_report_url(_get(config.ERSE_LISTING_URL, http).text)
                pdf = _get(url, http).content
            if args.dry_run:
                doc = parse(pdf, args.kind, vision=not args.no_vision, http=http)
                print(f"{doc.title} | published {doc.published_on} | {len(doc.chunks)} chunks\n")
                for c in doc.chunks:
                    print(f"## p.{c.page} {c.heading}\n{c.text}\n")
                return
            with psycopg.connect(agent_config.DATABASE_URL, autocommit=True) as conn:
                ingest(conn, pdf, url, args.kind, http=http, vision=not args.no_vision)
    except Exception:  # noqa: BLE001 - any failure must fail the job (email)
        log.exception("ERSE ingestion failed")
        sys.exit(1)


if __name__ == "__main__":
    main()