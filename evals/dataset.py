"""The evaluation questions (ADR-006): schema and loader for evals/questions.yaml.

Pydantic validates the file when it is loaded, so a typo ("tipe: answer", a tool
that does not exist) fails immediately with a clear message, not halfway through a
30-minute run.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

QUESTIONS_FILE = Path(__file__).with_name("questions.yaml")

Category = Literal["near", "route", "station", "worth", "erse", "clarification", "refusal"]
AnswerType = Literal["answer", "clarification", "refusal", "unavailable"]
ToolName = Literal["find_cheapest_nearby", "find_cheapest_on_route", "check_worth_it", "get_station_info",
                   "search_erse"]
TagKind = Literal["station", "price", "distance", "detour", "worth", "hours", "services", "address", "doc"]
DocKind = Literal["explainer", "study", "weekly_report"]

# LLM-as-judge criteria (evals/judge.py). The same four for every turn: the judge
# answers "n/a" when one does not apply (e.g. nothing was assumed).
Criterion = Literal["answers_question", "faithful", "states_assumptions", "clear_pt"]
CRITERIA: tuple[str, ...] = ("answers_question", "faithful", "states_assumptions", "clear_pt")


class Expect(BaseModel):
    """Deterministic checks for one turn."""

    model_config = ConfigDict(extra="forbid")            # a misspelled key is an error

    type: AnswerType
    tools: list[ToolName] = Field(default_factory=list)
    args: dict[ToolName, dict[str, str | float]] = Field(default_factory=dict)
    tags: list[TagKind] = Field(default_factory=list)
    doc_kinds: list[DocKind] = Field(default_factory=list)   # a cited ERSE passage comes from one of these (ADR-005)

    @model_validator(mode="after")
    def _args_need_their_tool(self) -> "Expect":
        missing = set(self.args) - set(self.tools)
        if missing:
            raise ValueError(f"args given for tools not in `tools`: {sorted(missing)}")
        return self

    @model_validator(mode="after")
    def _doc_kinds_need_a_citation(self) -> "Expect":
        if self.doc_kinds and "doc" not in self.tags:
            raise ValueError("doc_kinds needs 'doc' in `tags`")
        return self


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ask: str
    expect: Expect


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    category: Category
    turns: list[Turn] = Field(min_length=1)
    location: tuple[float, float] | None = None          # (lat, lon) shared by the user
    judge_note: str | None = None                        # what a good answer must do here, for the judge


def load_questions(path: Path = QUESTIONS_FILE, only: list[str] | None = None) -> list[Question]:
    """All questions, or those whose id starts with one of `only` (e.g. ["near", "worth-01"])."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    questions = [Question.model_validate(q) for q in raw["questions"]]

    ids = [q.id for q in questions]
    duplicated = sorted({i for i in ids if ids.count(i) > 1})
    if duplicated:
        raise ValueError(f"duplicated question ids: {duplicated}")

    if only:
        questions = [q for q in questions if any(q.id.startswith(prefix) for prefix in only)]
    return questions