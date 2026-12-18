"""Study Lab: the AI tools inside a course (tutor, roadmap, concept map, flashcards, case, debate...)."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.ai import Language

LabMode = Literal["tutor", "roadmap", "map", "flashcards", "case", "debate", "teachback", "reverse", "weakness", "notes"]

MAX_TEXT = 6000
MAX_HISTORY_ITEMS = 12
MAX_HISTORY_TEXT = 4000


class LabTurn(BaseModel):
    role: Literal["ai", "student"]
    text: str = ""

    @field_validator("text", mode="before")
    @classmethod
    def _cut(cls, v):
        return v[:MAX_HISTORY_TEXT] if isinstance(v, str) else v


class LabIn(BaseModel):
    mode: LabMode
    course_slug: str = Field(min_length=1, max_length=120)
    text: str = ""
    history: list[LabTurn] = []
    language: Language = "english"

    # Too much text is shortened, not rejected, so a long paste never breaks the screen.
    @field_validator("text", mode="before")
    @classmethod
    def _cut_text(cls, v):
        return v[:MAX_TEXT] if isinstance(v, str) else v

    @field_validator("history", mode="before")
    @classmethod
    def _last_turns(cls, v):
        return v[-MAX_HISTORY_ITEMS:] if isinstance(v, list) else v


class FlashcardOut(BaseModel):
    q: str
    a: str


class ConceptBranchOut(BaseModel):
    label: str
    points: list[str]


class ConceptTreeOut(BaseModel):
    title: str
    branches: list[ConceptBranchOut]


class LabOut(BaseModel):
    result: str = ""
    cards: list[FlashcardOut] = []
    tree: ConceptTreeOut | None = None


# ---------- the JSON shapes Gemini must return ----------
class FlashcardDeck(BaseModel):
    cards: list[FlashcardOut]


class ConceptTree(BaseModel):
    title: str
    branches: list[ConceptBranchOut]
