"""search_erse (ADR-005) on the real ERSE PDFs, in a transaction that is rolled back:
the documents in your database are hidden during the test and untouched after it.
Gemini is faked: full-text runs for real, vectors are set by the test."""

import os
import uuid
from datetime import date
from pathlib import Path

import psycopg
import pytest

from agent import config as agent_config
from agent.tools import erse_search
from agent.tools.erse_search import search_erse
from ingestion.erse import ingest

FIXTURES = Path(__file__).parent / "fixtures" / "erse"
needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


@pytest.fixture()
def conn(monkeypatch):
    """Only the two test documents are current, inside a transaction rolled back at the end."""
    monkeypatch.setattr(agent_config, "GEMINI_API_KEY", None)             # loading: no vectors
    monkeypatch.setattr("ingestion.raw_store.config.HF_TOKEN", None)
    run = uuid.uuid4().hex.encode()
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        try:
            connection.execute("UPDATE erse_document SET superseded = true")       # hide yours (rolled back)
            ingest(connection, (FIXTURES / "ersexplica-combustiveis.pdf").read_bytes() + run,
                   "test://explainer", "explainer", vision=False)
            ingest(connection, (FIXTURES / "relatorio-semanal-07dez-13dez.pdf").read_bytes() + run,
                   "test://weekly", "weekly_report", vision=False)
            yield connection
        finally:
            connection.rollback()


def _top(conn, question: str, n: int = 1) -> list[str]:
    return [c.heading for c in search_erse(conn, question, today=date(2026, 12, 11)).chunks[:n]]


@needs_db
@pytest.mark.parametrize("question, expected", [
    ("quanto do preço do gasóleo são impostos?", "Pergunta 09"),          # common words must not decide
    ("os preços sobem mais depressa do que descem?", "Pergunta 13"),
    ("há margens máximas nos combustíveis?", "Pergunta 18"),
    ("porque é mais caro do que em Espanha?", "Pergunta 15"),
    ("o que é o preço eficiente?", "Pergunta 08"),
    ("o que é a redução ISP+IVA afixada nos postos?", "Síntese semanal, ponto 5"),
    ("preco eficiente do gasoleo", "Gasóleo simples"),                     # no accents typed
])
def test_full_text_finds_the_passage_that_answers(conn, question, expected):
    assert _top(conn, question)[0].startswith(expected)


@needs_db
def test_nothing_relevant_means_no_results(conn):
    result = search_erse(conn, "asdf qwerty", today=date(2026, 12, 11))
    assert result.status == "no_results" and not result.used_vectors


@needs_db
def test_vectors_find_what_full_text_cannot(conn, monkeypatch):
    """A paraphrase with no word in common: only the vector search can find it, and RRF keeps it."""
    spain = conn.execute(
        """
        SELECT c.chunk_id
        FROM erse_chunk AS c
        JOIN erse_document AS d ON d.doc_id = c.doc_id
        WHERE NOT d.superseded AND c.heading LIKE 'Pergunta 15:%%'
        """).fetchone()[0]
    one_hot = [0.0] * agent_config.EMBED_DIM
    one_hot[0] = 1.0
    other = [0.0] * agent_config.EMBED_DIM
    other[1] = 1.0
    conn.execute("UPDATE erse_chunk SET embedding = %s::vector", (str(other),))
    conn.execute("UPDATE erse_chunk SET embedding = %s::vector WHERE chunk_id = %s", (str(one_hot), spain))
    monkeypatch.setattr(erse_search, "embed", lambda texts, task, **kw: [one_hot])
    result = search_erse(conn, "zzzz yyyy", today=date(2026, 12, 11))         # no full-text match at all
    assert result.used_vectors and result.chunks[0].chunk_id == spain


@needs_db
def test_old_weekly_report_is_flagged_stale(conn):
    assert not search_erse(conn, "ISP", today=date(2026, 12, 20)).stale         # week ended 13/12
    result = search_erse(conn, "ISP", today=date(2026, 12, 31))
    assert result.stale and result.latest_week_end == date(2026, 12, 13)


@needs_db
def test_superseded_documents_are_never_returned(conn):
    conn.execute("UPDATE erse_document SET superseded = true WHERE url = 'test://weekly'")
    assert not any(c.kind == "weekly_report" for c in search_erse(conn, "ISP gasóleo semana").chunks)