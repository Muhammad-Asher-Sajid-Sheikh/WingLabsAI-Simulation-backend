from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.ai import Language

InputMode = Literal["text", "voice"]


class TopicOut(BaseModel):
    topic: str
    title: str


class StartIn(BaseModel):
    topic: str = Field(min_length=1, max_length=60)


class SessionOut(BaseModel):
    session_id: int
    topic: str
    year: int
    title: str
    story: str
    weather: str
    clues: list[str]
    task: str
    attempts_used: int
    attempts_left: int


class AttemptIn(BaseModel):
    answer: str = Field(min_length=20, max_length=4000)
    language: Language = "english"
    input_mode: InputMode = "text"

    @field_validator("answer", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class AttemptOut(BaseModel):
    id: int
    scenario_id: str
    attempt_number: int
    attempts_left: int
    session_finished: bool
    input_mode: InputMode
    score: int
    cause_score: int
    solution_score: int
    reasoning_score: int
    accident_prevented: bool
    cancelled_flight: bool
    feedback: str
    missed_points: list[str]
    actual_cause: str | None
    recommended_solutions: list[str] | None
    created_at: datetime


class AttemptHistoryOut(BaseModel):
    id: int
    scenario_id: str
    answer: str
    input_mode: InputMode
    score: int
    accident_prevented: bool
    created_at: datetime


class TranscriptOut(BaseModel):
    text: str


class TimeTravelEvaluation(BaseModel):
    """JSON shape Gemini must return when grading."""

    cancels_flight: bool
    cause_score: int = Field(ge=0, le=40)
    solution_score: int = Field(ge=0, le=40)
    reasoning_score: int = Field(ge=0, le=20)
    feedback: str
    missed_points: list[str] = []
