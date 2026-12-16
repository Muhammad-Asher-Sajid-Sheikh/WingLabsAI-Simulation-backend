from datetime import datetime

from pydantic import BaseModel, Field


class QuizStartIn(BaseModel):
    course_slug: str
    page_id: int | None = None   # optional: quiz only on this page
    count: int | None = Field(default=None, ge=1, le=20)


class QuizQuestionOut(BaseModel):
    """Never includes the correct answer."""

    id: int
    question_text: str
    options: list[str]
    difficulty: int
    topic: str


class QuizStartOut(BaseModel):
    attempt_id: int
    course_slug: str
    difficulty: int
    questions: list[QuizQuestionOut]


class AnswerIn(BaseModel):
    question_id: int
    selected_index: int = Field(ge=0, le=3)


class QuizSubmitIn(BaseModel):
    answers: list[AnswerIn]


class QuizResultItem(BaseModel):
    question_id: int
    question_text: str
    options: list[str]
    selected_index: int | None
    correct_index: int
    is_correct: bool
    explanation: str


class QuizSubmitOut(BaseModel):
    attempt_id: int
    score: int
    total: int
    percent: int
    points_awarded: int
    total_points: int
    difficulty: int
    next_difficulty: int
    results: list[QuizResultItem]


class QuizHistoryItem(BaseModel):
    attempt_id: int
    course_id: int | None
    difficulty: int
    score: int
    total: int
    submitted: bool
    created_at: datetime
