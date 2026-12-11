"""ERSE citations in answers (ADR-005, stage 3): the {doc:ID} tag, the rule that every
number of a cited sentence is printed in the passage, and the dated sources.
Pure Python: passages are built here, as search_erse returns them."""

from datetime import date

import pytest

from agent.answer import Evidence, fallback, render, style_errors, validate
from agent.answer.map import map_points
from agent.answer.render import memory_text
from agent.tools.schemas import ErseChunk, ErseSearchResult
from tests.test_answer import NEARBY

WEEKLY_URL = "https://www.erse.pt/media/paznuetu/relatorio-semanal-07dez-13dez.pdf"
ISP = ErseChunk(
    chunk_id=161, kind="weekly_report", url=WEEKLY_URL,
    title="ERSE, relatório semanal de supervisão dos preços (07/12 a 13/12/2026)",
    published_on=date(2026, 12, 7), period_start=date(2026, 12, 7), period_end=date(2026, 12, 13),
    heading="Síntese semanal, ponto 2", score=0.03,
    text="2. Para a semana de 07 de dezembro a 13 de dezembro de 2026, a Portaria n.º 562-A/2026/1, "
         "de 27 de novembro, fixa as taxas unitárias do ISP em 46,819 cênt./l na gasolina sem chumbo e "
         "29,415 cênt./l no gasóleo rodoviário.")
CO2 = ISP.model_copy(update={
    "chunk_id": 162, "heading": "Síntese semanal, ponto 3",
    "text": "3. A estas taxas acresce a taxa de adicionamento sobre as emissões de CO₂, correspondendo a "
            "0,15911 €/l na gasolina e 0,17334 €/l no gasóleo."})
TAXES = ErseChunk(
    chunk_id=147, kind="explainer", url="https://www.erse.pt/media/ufnnnqen/ersexplica_combustiveis.pdf",
    title="ERSExplica: 20 Perguntas & 20 Respostas sobre a formação e evolução dos preços dos combustíveis",
    published_on=date(2026, 8, 13), heading="Pergunta 09: Que impostos paga o consumidor num litro de combustível?",
    score=0.02,
    text="A fiscalidade dos combustíveis integra três componentes principais: o ISP, o adicionamento sobre as "
         "emissões de CO₂ e o IVA. Já o IVA, à taxa de 23%, incide sobre o preço antes de impostos.")


def _ev(stale: bool = False) -> Evidence:
    ev = Evidence()
    ev.add(ErseSearchResult(status="ok", query="impostos", chunks=[ISP, CO2, TAXES], used_vectors=True,
                            stale=stale, latest_week_end=date(2026, 12, 13)))
    return ev


# -----------------------------------------------------------------------------
# Validator
# -----------------------------------------------------------------------------
def test_numbers_printed_in_the_cited_passage_pass():
    text = ("TYPE: answer\nEsta semana o ISP do gasóleo é de 29,415 cênt./l {doc:161}. "
            "O IVA é de 23% {doc:147}.")
    assert validate(text, _ev()) == [] and style_errors(text, _ev()) == []


def test_a_number_the_model_computed_is_rejected():
    # 0,29415 €/l is the same tax converted by the model: not what the passage prints
    errors = validate("TYPE: answer\nO ISP do gasóleo é de 0,29415 €/l {doc:161}.", _ev())
    assert any("'0,29415' is not in the cited ERSE passage" in e for e in errors)


def test_a_number_from_another_passage_is_rejected():
    errors = validate("TYPE: answer\nO adicionamento de CO₂ no gasóleo é 0,17334 €/l {doc:161}.", _ev())
    assert any("'0,17334'" in e for e in errors)                           # it is in doc:162, not 161


def test_a_decimal_point_counts_as_the_comma_the_passage_prints():
    assert validate("TYPE: answer\nO ISP do gasóleo é de 29.415 cênt./l {doc:161}.", _ev()) == []


def test_numbers_without_a_citation_stay_forbidden():
    errors = validate("TYPE: answer\nO IVA é de 23% {doc:147}. O ISP é de 29,415 cênt./l.", _ev())
    assert any("typed by hand" in e for e in errors)                       # second sentence cites nothing


def test_a_passage_not_returned_this_turn_cannot_be_cited():
    errors = validate("TYPE: answer\nO IVA é de 23% {doc:999}.", _ev())
    assert any("{doc:999} refers to data no tool returned" in e for e in errors)


def test_an_answer_from_the_documents_must_cite_them():
    errors = validate("TYPE: answer\nO preço tem impostos e IVA.", _ev())
    assert any("{doc:ID}" in e for e in errors)


# -----------------------------------------------------------------------------
# Renderer and sources
# -----------------------------------------------------------------------------
def test_citations_are_numbered_per_document_with_dated_sources():
    text = ("TYPE: answer\nO ISP do gasóleo é de 29,415 cênt./l {doc:161}, a que acresce o CO₂ {doc:162}. "
            "O IVA é de 23% {doc:147}.")
    final = render(text, _ev())
    assert "29,415 cênt./l [1], a que acresce o CO₂ [1]. O IVA é de 23% [2]." in final.text   # same report: [1]
    assert f"[1] ERSE, relatório semanal de supervisão dos preços (07/12 a 13/12/2026): {WEEKLY_URL}" in final.text
    assert "[2] ERSExplica: 20 Perguntas & 20 Respostas" in final.text and "publicado a 13/08/2026" in final.text
    assert "DGEG" not in final.text                                        # no station facts, no DGEG source


def test_a_stale_weekly_report_is_flagged():
    final = render("TYPE: answer\nO ISP do gasóleo é de 29,415 cênt./l {doc:161}.", _ev(stale=True))
    assert "pode estar desatualizado" in final.text


def test_memory_keeps_no_passage_id():
    remembered = memory_text("TYPE: answer\nO IVA é de 23% {doc:147}.", _ev())
    assert "{doc:" not in remembered and "[ERSE]" in remembered


def test_a_passage_id_never_puts_a_station_on_the_map():
    ev = _ev()
    ev.add(NEARBY)                                                         # stations 111 and 222
    ev.docs[111] = ISP.model_copy(update={"chunk_id": 111})                # a passage with a station's id
    points = map_points("TYPE: answer\nO IVA é de 23% {doc:111}.", ev)
    assert points == []


def test_the_fallback_quotes_the_passages_with_their_sources():
    final = fallback(_ev())
    assert final.text.startswith("Encontrei isto nos documentos da ERSE:")
    assert "29,415 cênt./l" in final.text and "[1]" in final.text and WEEKLY_URL in final.text


@pytest.mark.parametrize("sentence", [
    "Portaria n.º 562-A/2026/1 fixa o ISP {doc:161}.",                    # a legal reference, as printed
    "Desde 1 de dezembro de 2025 as taxas mudam {doc:161}." ,             # 1 and 2025 are not in doc:161...
])
def test_references_and_dates_follow_the_same_rule(sentence):
    errors = validate(f"TYPE: answer\n{sentence}", _ev())
    if "562-A" in sentence:
        assert errors == []
    else:
        assert any("'2025'" in e for e in errors)                        # ...so they are rejected
