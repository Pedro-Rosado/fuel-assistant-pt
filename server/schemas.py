"""What the public API receives and returns (ADR-007). Pydantic validates every
request before any code runs: a bad request is a 422, never a model call."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent.answer.map import MapPoint, MapRoute
from server import config


class SharedLocation(BaseModel):
    """The user's position, from the browser's "use my location"."""

    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=config.MAX_MESSAGE_CHARS)
    conversation_id: str = Field(pattern=r"^[A-Za-z0-9_\-:]{1,64}$")   # a UUID made by the browser
    location: SharedLocation | None = None


class ChatResponse(BaseModel):
    type: Literal["answer", "clarification", "refusal", "unavailable"]
    text: str                                     # Markdown, sources included
    options: list[str] = Field(default_factory=list)          # clarification buttons
    stations: list[MapPoint] = Field(default_factory=list)    # for the map
    route: MapRoute | None = None                 # a route answer: the route, and the route with each detour
    question: str                                 # what was answered (a click becomes the full question)
    cached: bool = False                          # answered from the answer cache (no model call)


class LimitReached(BaseModel):
    """The body of a 429: which limit, and what to tell the user."""

    limit: Literal["ip", "global"]
    message: str