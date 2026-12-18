from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_SCORE = 1_000_000_000  # sanity ceiling, so a buggy client cannot store absurd numbers


class SimUserOut(BaseModel):
    """What Unity needs for its name-only login: who exists, and their id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str


class SimScoreIn(BaseModel):
    user_id: int = Field(gt=0)
    user_name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    score: float = Field(ge=0, le=MAX_SCORE, allow_inf_nan=False)

    @field_validator("user_name", "email", mode="before")
    @classmethod
    def _blank_to_none(cls, v):
        # Unity's JsonUtility cannot send null strings; it sends "" instead. Treat "" / spaces as "not provided".
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v


class SimScoreOut(BaseModel):
    id: int
    user_id: int
    user_name: str
    score: float
    best_score: float          # this player's highest score so far (including this one)
    is_personal_best: bool     # True if this score beat all their earlier ones (or it is their first)
    created_at: datetime


class SimResultIn(BaseModel):
    score: float = Field(ge=0, le=MAX_SCORE, allow_inf_nan=False)
    notes: str = Field(min_length=1, max_length=5000)

    @field_validator("notes", mode="before")
    @classmethod
    def validate_notes(cls, value):
        if isinstance(value, str):
            value = value.strip()
        return value


class SimResultOut(BaseModel):
    id: int
    user_id: int
    score: float
    notes: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SimScenarioResultIn(BaseModel):
    user_id: int = Field(gt=0)
    scenario_id: Literal[1, 2, 3]
    score: float = Field(ge=0, le=MAX_SCORE, allow_inf_nan=False)
    notes: str = Field(min_length=1, max_length=5000)

    @field_validator("scenario_id", mode="before")
    @classmethod
    def validate_scenario_id(cls, value):
        if isinstance(value, bool) or not isinstance(value, int) or value not in (1, 2, 3):
            raise ValueError("scenario_id must be one of 1, 2, or 3")
        return value

    @field_validator("notes", mode="before")
    @classmethod
    def validate_notes(cls, value):
        if isinstance(value, str):
            value = value.strip()
        return value


class SimScenarioResultOut(BaseModel):
    id: int
    user_id: int
    scenario_id: int
    score: float
    notes: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
