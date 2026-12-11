"""ERSE documents for retrieval (ADR-005): extraction from the real PDFs, the vision
check, embeddings and the listing page. No network: Gemini is faked; the database
test needs DATABASE_URL (db/006_erse.sql applied)."""

import json
import os
import uuid
from pathlib import Path

import httpx
import psycopg
import pytest

from agent import config as agent_config
from agent.embeddings import EmbeddingError, embed
from ingestion.erse import _supplements, ingest, latest_report_url
from ingestion.erse_extract import explainer, weekly_report
from ingestion.erse_vision import Breakdown, breakdown_chunks, problems

FIXTURES = Path(__file__).parent / "fixtures" / "erse"
WEEKLY = (FIXTURES / "relatorio-semanal-07dez-13dez.pdf").read_bytes()
EXPLAINER = (FIXTURES / "ersexplica-combustiveis.pdf").read_bytes()
needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


# -----------------------------------------------------------------------------
# Weekly report
# -----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def report():
    return weekly_report(WEEKLY)


def _chunk(doc, heading_part: str) -> str:
    return next(c.text for c in doc.chunks if heading_part in c.heading)


def test_the_week_comes_from_the_first_page(report):
    assert (str(report.period_start), str(report.period_end)) == ("2026-12-07", "2026-12-13")
    assert "07/12 a 13/12/2026" in report.title


def test_one_chunk_per_synthesis_point_in_number_order(report):
    points = [c.heading for c in report.chunks if c.heading.startswith("Síntese semanal")]
    assert points == [f"Síntese semanal, ponto {n}" for n in range(1, 12)]   # 11 printed before 10 in the PDF


def test_numbers_are_copied_as_printed(report):
    """The citation check compares numbers with this text: they must be intact."""
    isp = _chunk(report, "ponto 2")
    assert "46,819 cênt./l na gasolina sem chumbo e 29,415 cênt./l" in isp
    assert "Portaria n.º 562-A/2026/1" in isp
    reduction = _chunk(report, "ponto 5")
    assert "19,7 cênt./l" in reduction                       # pypdf printed "19, 7"
    assert "Portaria n.º 539-A/2026/1" in reduction           # a number split over two lines
    assert "1,887 €/l na gasolina 95 simples e em 2,022 €/l" in _chunk(report, "ponto 7")


def test_the_four_week_tables_become_one_line_per_week(report):
    diesel = _chunk(report, "Gasóleo simples: Preço Eficiente, Preço de Pórtico")
    assert ("Semana de 30-11-2026 a 06-12-2026: Preço Eficiente 2,022 €/l; Preço de Pórtico 2,064 €/l "
            "(desvio ao Preço Eficiente de 4,1 cênt/l, 2,0%); Preço com Descontos 1,981 €/l "
            "(desvio ao Preço Eficiente de -4,1 cênt/l, -2,1%).") in diesel
    assert diesel.count("Semana de") == 4


def test_international_quotes_per_fuel(report):
    assert "04-12-2026: 0,636 €/l" in _chunk(report, "Gasolina 95 simples: cotação")
    assert "04-12-2026: 0,852 €/l" in _chunk(report, "Gasóleo simples: cotação")
    assert "ULSD 10 ppmS" in _chunk(report, "Gasóleo simples: cotação")


def test_no_page_furniture_or_font_artefacts(report):
    text = " ".join(c.text for c in report.chunks)
    assert "Síntese semanal (continuação)" not in text
    assert not any("\ue000" <= ch <= "\uf8ff" or ch == "\ufffe" for ch in text)


# -----------------------------------------------------------------------------
# ERSExplica
# -----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def guide():
    return explainer(EXPLAINER, _supplements())


def test_explainer_has_intro_conclusions_and_twenty_questions(guide):
    questions = [c.heading for c in guide.chunks if c.heading.startswith("Pergunta")]
    assert len(questions) == 20
    assert len([c for c in guide.chunks if c.heading.startswith("Principais conclusões")]) == 5
    assert str(guide.published_on) == "2026-08-13"


def test_a_question_that_wraps_keeps_its_whole_text(guide):
    assert any(h.endswith("Preço de Pórtico e Preço com Descontos?") for h in (c.heading for c in guide.chunks))


def test_the_last_answer_stops_before_the_links(guide):
    assert "MAIS INFORMAÇÃO" not in _chunk(guide, "Pergunta 20")


def test_an_answer_printed_as_an_image_uses_the_transcription(guide):
    q01 = _chunk(guide, "Pergunta 01")
    assert "Logística primária: receção, armazenagem" in q01 and q01.count("São quatro as componentes") == 1


def test_numbers_in_answers_are_intact(guide):
    spain = _chunk(guide, "Pergunta 15")
    assert "41,8 cênt./l na gasolina e 25,1 cênt./l no gasóleo" in spain
    assert "à taxa de 23%" in _chunk(guide, "Pergunta 09")


# -----------------------------------------------------------------------------
# Breakdown chart (vision model, faked) and its arithmetic check
# -----------------------------------------------------------------------------
PETROL = {"fuel": "Gasolina 95 Simples", "total_eur": "1,887", "components": [
    {"name": "Impostos", "share_pct": "51,9", "eur": "0,980"},
    {"name": "Retalho", "share_pct": "9.8", "eur": "0.185"},                 # as printed: a dot
    {"name": "Incorporação de biocombustíveis", "share_pct": "3,8", "eur": "0,071"},
    {"name": "Logística e reservas", "share_pct": "0,3", "eur": "0,006"},
    {"name": "Cotação e frete", "share_pct": "34,2", "eur": "0,645"}]}
DIESEL = {"fuel": "Gasóleo Simples", "total_eur": "2,022", "components": [
    {"name": "Impostos", "share_pct": "41,8", "eur": "0,846"},
    {"name": "Retalho", "share_pct": "9,3", "eur": "0,188"},
    {"name": "Incorporação de biocombustíveis", "share_pct": "3,8", "eur": "0,077"},
    {"name": "Logística e reservas", "share_pct": "0,3", "eur": "0,006"},
    {"name": "Cotação e frete", "share_pct": "44,8", "eur": "0,906"}]}


@pytest.fixture(autouse=True)
def gemini_key(monkeypatch):
    monkeypatch.setattr(agent_config, "GEMINI_API_KEY", "test-key")     # faked calls only


def _gemini(fuels: list[dict]) -> httpx.Client:
    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["contents"][0]["parts"][0]["inline_data"]["mime_type"] == "application/pdf"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps({"fuels": fuels})}]}}]})
    return httpx.Client(transport=httpx.MockTransport(answer))


def test_a_breakdown_that_adds_up_becomes_a_chunk():
    chunks = breakdown_chunks(WEEKLY, "semana de 07-12-2026 a 13-12-2026", http=_gemini([PETROL, DIESEL]))
    assert len(chunks) == 2
    assert "Impostos 51,9% (0,980 €/l); Retalho 9,8% (0,185 €/l)" in chunks[0].text
    assert chunks[1].text.startswith("Desagregação do Preço Eficiente (Gasóleo simples), semana de 07-12-2026")


def test_a_misread_number_is_rejected():
    wrong = json.loads(json.dumps(PETROL))
    wrong["components"][0]["eur"] = "0,890"                                 # 0,980 read as 0,890
    chunks = breakdown_chunks(WEEKLY, "semana", http=_gemini([wrong, DIESEL]))
    assert [c.heading.split(":")[0] for c in chunks] == ["Gasóleo simples"]          # petrol dropped
    assert problems(Breakdown.model_validate(wrong), "1,887") == ["components sum to 1.797, total is 1.887"]


def test_a_total_different_from_the_printed_one_is_rejected():
    assert problems(Breakdown.model_validate(PETROL), "1,888")


def test_a_failing_model_loses_only_the_breakdown():
    broken = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429, json={})))
    assert breakdown_chunks(WEEKLY, "semana", http=broken) == []


def test_a_slow_model_gets_a_second_chance():
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [
            {"text": json.dumps({"fuels": [PETROL, DIESEL]})}]}}]})

    chunks = breakdown_chunks(WEEKLY, "semana", http=httpx.Client(transport=httpx.MockTransport(answer)))
    assert len(calls) == 2 and len(chunks) == 2


def test_no_key_no_breakdown(monkeypatch):
    monkeypatch.setattr(agent_config, "GEMINI_API_KEY", None)
    assert breakdown_chunks(WEEKLY, "semana") == []


# -----------------------------------------------------------------------------
# Embeddings (faked) and the listing page
# -----------------------------------------------------------------------------
def test_embeddings_are_batched_and_unit_length(monkeypatch):
    monkeypatch.setattr(agent_config, "EMBED_BATCH", 2)
    sizes = []

    def answer(request: httpx.Request) -> httpx.Response:
        n = len(json.loads(request.content)["requests"])
        sizes.append(n)
        return httpx.Response(200, json={"embeddings": [{"values": [3.0, 4.0] + [0.0] * 766}] * n})

    vectors = embed(["a", "b", "c"], "RETRIEVAL_DOCUMENT", http=httpx.Client(transport=httpx.MockTransport(answer)))
    assert sizes == [2, 1] and len(vectors) == 3
    assert vectors[0][:2] == [0.6, 0.8]                                       # normalised: |v| = 1


def test_embedding_failures_raise_one_error_type(monkeypatch):
    quota = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429, json={})))
    with pytest.raises(EmbeddingError):
        embed(["a"], "RETRIEVAL_QUERY", http=quota)
    monkeypatch.setattr(agent_config, "GEMINI_API_KEY", None)
    with pytest.raises(EmbeddingError):
        embed(["a"], "RETRIEVAL_QUERY")


def test_the_newest_report_link_is_found():
    html = ('<h3>2026</h3><a href="/media/paznuetu/relat%C3%B3rio-semanal-07dez-13dez.pdf">Semana de 07 ...</a>'
            '<a href="/media/thkb4ic3/relatório-semanal-30nov-06dez.pdf">Semana de 30 ...</a>')
    assert latest_report_url(html) == "https://www.erse.pt/media/paznuetu/relat%C3%B3rio-semanal-07dez-13dez.pdf"
    with pytest.raises(RuntimeError):
        latest_report_url("<html>no reports</html>")


# -----------------------------------------------------------------------------
# Database: load, skip a repeated PDF, supersede the previous week.
# Everything runs inside one transaction that is rolled back: the documents you loaded
# in your database (dev branch) are never superseded or deleted by the tests.
# -----------------------------------------------------------------------------
@needs_db
def test_load_skip_and_supersede(monkeypatch):
    monkeypatch.setattr(agent_config, "GEMINI_API_KEY", None)          # no vectors: full-text only
    monkeypatch.setattr("ingestion.raw_store.config.HF_TOKEN", None)
    run = uuid.uuid4().hex.encode()                                     # a new sha256 on every run
    older, current = WEEKLY + b"%older" + run, WEEKLY + b"%current" + run
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:          # not autocommit: one transaction
        try:
            first = ingest(conn, older, "test://older", "weekly_report", vision=False)
            second = ingest(conn, current, "test://current", "weekly_report", vision=False)
            assert ingest(conn, current, "test://current", "weekly_report", vision=False) is None
            rows = dict(conn.execute("SELECT doc_id, superseded FROM erse_document WHERE doc_id IN (%s, %s)",
                                     (first, second)).fetchall())
            assert rows == {first: True, second: False}
            found = conn.execute(
                "SELECT count(*) FROM erse_chunk WHERE doc_id = %s AND tsv @@ websearch_to_tsquery('pt_unaccent', %s)",
                (second, "taxas do ISP")).fetchone()[0]
            assert found >= 1
            monkeypatch.setattr("ingestion.raw_store.config.HF_TOKEN", "token")      # the copy fails...
            monkeypatch.setattr("ingestion.raw_store.config.HF_REPO_ID", "not a valid id")
            third = ingest(conn, current + b"%third", "test://third", "weekly_report", vision=False)
            assert third is not None                                             # ...the load stands
        finally:
            conn.rollback()