"""search_erse as an agent tool (ADR-005, stage 4): what the MODEL gets back, what goes
into the Evidence, and the whole loop with a scripted model that cites a passage.

The search itself is faked (tests/test_erse_search.py tests it against the database),
so these tests need no database, no Gemini key and no network.
"""

from datetime import date

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.utils.function_calling import convert_to_openai_tool

import agent.agent_tools as agent_tools
from agent import config
from agent.agent_tools import AGENT_TOOLS, AgentContext, run_search_erse
from agent.answer.validate import _numbers
from agent.assistant import ask
from agent.models import ModelSpec, Rung
from agent.tools.schemas import ErseChunk, ErseSearchResult

WEEKLY_URL = "https://www.erse.pt/media/relatorio-semanal-07dez-13dez.pdf"

ISP = ErseChunk(
    chunk_id=161, kind="weekly_report", url=WEEKLY_URL,
    title="ERSE, relatório semanal de supervisão dos preços (07/12 a 13/12/2026)",
    published_on=date(2026, 12, 7), period_start=date(2026, 12, 7), period_end=date(2026, 12, 13),
    heading="Síntese semanal, ponto 2", score=0.03,
    text="2. Para a semana de 07 de dezembro a 13 de dezembro de 2026, a Portaria n.º 562-A/2026/1 "
         "fixa as taxas unitárias do ISP em 46,819 cênt./l na gasolina sem chumbo e 29,415 cênt./l "
         "no gasóleo rodoviário.")


def _result(*chunks: ErseChunk, stale: bool = False) -> ErseSearchResult:
    return ErseSearchResult(status="ok" if chunks else "no_results", query="q", chunks=list(chunks),
                            used_vectors=True, stale=stale, latest_week_end=date(2026, 12, 13))


@pytest.fixture()
def fake_search(monkeypatch):
    """Replace the database search; the test sets what it returns."""
    box: dict = {"result": _result(ISP), "questions": []}

    def search(conn, question, **kwargs):
        box["questions"].append(question)
        return box["result"]

    monkeypatch.setattr(agent_tools, "erse_passages", search)
    return box


# -----------------------------------------------------------------------------
# The tool as the model sees it
# -----------------------------------------------------------------------------
def test_the_tool_is_offered_with_one_required_question():
    tool = next(t for t in AGENT_TOOLS if t.name == "search_erse")
    params = convert_to_openai_tool(tool)["function"]["parameters"]
    assert params["required"] == ["question"]
    assert "runtime" not in params["properties"]


def test_passages_reach_the_model_with_their_ids_and_the_evidence_in_full(fake_search):
    ctx = AgentContext(conn=None)
    reply = run_search_erse(ctx, "qual é o ISP do gasóleo?")

    assert reply["status"] == "ok"
    assert reply["passages"][0]["chunk_id"] == 161
    assert "07/12 a 13/12/2026" in reply["passages"][0]["source"]      # the model can say which week
    assert "{doc:CHUNK_ID}" in reply["next"]
    assert "stale" not in reply
    assert ctx.evidence.docs[161] == ISP                                 # the validator checks against this
    assert fake_search["questions"] == ["qual é o ISP do gasóleo?"]


def test_a_long_passage_is_cut_between_words_never_inside_a_number(fake_search, monkeypatch):
    monkeypatch.setattr(config, "ERSE_PASSAGE_CHARS", 60)
    long = ISP.model_copy(update={"text": "O ISP do gasóleo fica em 29,415 cênt./l e o da gasolina em 46,819 cênt./l."})
    fake_search["result"] = _result(long)
    ctx = AgentContext(conn=None)

    shown = run_search_erse(ctx, "isp")["passages"][0]["text"]

    assert shown == "O ISP do gasóleo fica em 29,415 cênt./l e o da gasolina em (...)"   # cut before "46,819"
    assert _numbers(shown) <= _numbers(long.text)                       # no number cut in half
    assert ctx.evidence.docs[161].text == long.text                     # the Evidence keeps it whole


def test_nothing_found_is_a_refusal_never_an_answer_from_memory(fake_search):
    fake_search["result"] = _result()
    reply = run_search_erse(AgentContext(conn=None), "qual é o ISP em França?")
    assert reply["status"] == "no_results"
    assert "TYPE: refusal" in reply["next"] and "memory" in reply["next"]


def test_an_old_weekly_report_is_flagged(fake_search):
    fake_search["result"] = _result(ISP, stale=True)
    ctx = AgentContext(conn=None)
    assert run_search_erse(ctx, "isp")["stale"] is True
    assert ctx.evidence.erse_stale


def test_a_failing_search_becomes_unavailable(monkeypatch):
    def broken(conn, question, **kwargs):
        raise RuntimeError("database down")

    monkeypatch.setattr(agent_tools, "erse_passages", broken)
    ctx = AgentContext(conn=None)
    assert run_search_erse(ctx, "isp")["status"] == "unavailable"
    assert ctx.evidence.unavailable


# -----------------------------------------------------------------------------
# The whole loop: a scripted model searches, cites, and the answer is checked
# -----------------------------------------------------------------------------
class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


SEARCH = AIMessage(content="", tool_calls=[{"name": "search_erse", "id": "call-1",
                                            "args": {"question": "qual é o ISP do gasóleo esta semana?"}}])


def _ask(*answers: str):
    model = ScriptedModel(messages=iter([SEARCH, *[AIMessage(content=a) for a in answers]]))
    ladder = [Rung(name="medium", specs=[ModelSpec("fake", "medium")], models=[model])]
    return ask("qual é o ISP do gasóleo esta semana?", None, ladder=ladder, context=AgentContext(conn=None))


def test_a_cited_answer_is_shown_with_its_source(fake_search):
    reply = _ask("TYPE: answer\nEsta semana, o ISP do gasóleo é de 29,415 cênt./l {doc:161}.")

    assert reply.answer.type == "answer" and not reply.answer.used_fallback
    assert "29,415 cênt./l [1]" in reply.answer.text
    assert "[1] ERSE, relatório semanal" in reply.answer.text and WEEKLY_URL in reply.answer.text
    assert reply.trace.tool_calls[0].startswith("search_erse(")


def test_a_number_not_in_the_passage_is_rejected_and_retried(fake_search):
    reply = _ask("TYPE: answer\nO ISP do gasóleo é de 0,29 €/l {doc:161}.",          # converted: not printed
                 "TYPE: answer\nO ISP do gasóleo é de 29,415 cênt./l {doc:161}.")

    assert reply.trace.attempts == 2
    assert any("0,29" in error for error in reply.trace.rejections[0])
    assert "29,415 cênt./l" in reply.answer.text