"""Two kinds of schemas live here:
1) API request/response models for /ai/* endpoints
2) The JSON shapes we ask Gemini to return (validated before anything is saved)."""
from typing import Literal

from pydantic import BaseModel, Field

Language = Literal["english", "roman_urdu"]


# ---------- API: highlight actions ----------
class HighlightIn(BaseModel):
    text: str = Field(min_length=3, max_length=3000)   # the highlighted paragraph / line
    page_id: int | None = None                          # optional context: which lesson it is from
    language: Language = "english"


class TextResultOut(BaseModel):
    result: str


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    page_id: int
    language: Language = "english"


class HighlightQuestionOut(BaseModel):
    question: str
    options: list[str]
    correct_index: int
    explanation: str


class HighlightQuizOut(BaseModel):
    questions: list[HighlightQuestionOut]


# ---------- Gemini JSON shapes ----------
class OutlinePage(BaseModel):
    title: str


class OutlineModule(BaseModel):
    title: str
    pages: list[OutlinePage]


class CourseOutline(BaseModel):
    title: str
    description: str
    modules: list[OutlineModule]


class GeneratedMCQ(BaseModel):
    page_index: int = 0
    question: str
    options: list[str]
    correct_index: int
    explanation: str = ""


class MCQBatch(BaseModel):
    questions: list[GeneratedMCQ]


class RubricItem(BaseModel):
    criterion: str
    max: int = Field(ge=1, le=100)


class ProjectDraft(BaseModel):
    title: str
    brief: str
    rubric: list[RubricItem]
    difficulty: int = Field(default=2, ge=1, le=5)


class CriterionReview(BaseModel):
    criterion: str
    score: int = Field(ge=0)
    comment: str = ""


class ProjectReview(BaseModel):
    criteria: list[CriterionReview]
    summary: str
    improvements: list[str] = []
