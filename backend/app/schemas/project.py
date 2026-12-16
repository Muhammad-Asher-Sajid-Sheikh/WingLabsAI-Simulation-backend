from datetime import datetime

from pydantic import BaseModel, Field


class ProjectOut(BaseModel):
    id: int
    course_id: int
    title: str
    brief: str
    rubric: list[dict] | None
    difficulty: int


class SubmissionIn(BaseModel):
    notes: str = Field(min_length=10, max_length=10000)   # explanation and/or pasted code
    repo_url: str | None = Field(default=None, max_length=500)


class SubmissionOut(BaseModel):
    id: int
    project_id: int
    repo_url: str | None
    notes: str
    status: str                 # submitted | reviewed
    ai_score: int | None        # 0..100
    ai_feedback: str | None     # Markdown
    points_awarded: int = 0
    created_at: datetime
