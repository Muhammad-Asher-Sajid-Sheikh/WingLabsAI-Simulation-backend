"""The buttons that appear when a user highlights text: analogy, another example, quick quiz, ask the tutor."""
import random

from sqlalchemy.orm import Session

from app.models.course import Page
from app.prompts import highlight as prompts
from app.schemas.ai import GeneratedMCQ, HighlightQuestionOut, HighlightQuizOut, MCQBatch
from app.services import ai_service
from app.services.ai_service import AIServiceError
from app.services.quiz_service import _normalize_mcq


def _context(db: Session, page_id: int | None) -> tuple[str | None, str | None, Page | None]:
    if page_id is None:
        return None, None, None
    page = db.get(Page, page_id)
    if page is None:
        return None, None, None
    return page.module.course.title, page.title, page


def explain_with_analogy(db: Session, text: str, language: str, page_id: int | None = None) -> str:
    course, title, _ = _context(db, page_id)
    return ai_service.generate_text(
        prompts.analogy_prompt(text.strip(), language, course, title), system=prompts.SYSTEM, temperature=0.9
    ).strip()


def give_example(db: Session, text: str, language: str, page_id: int | None = None) -> str:
    course, title, _ = _context(db, page_id)
    return ai_service.generate_text(
        prompts.example_prompt(text.strip(), language, course, title), system=prompts.SYSTEM, temperature=1.0
    ).strip()


def quiz_from_text(db: Session, text: str, language: str, page_id: int | None = None, count: int = 3) -> HighlightQuizOut:
    course, title, _ = _context(db, page_id)
    batch = ai_service.generate_json(
        prompts.quiz_prompt(text.strip(), language, count, course, title), MCQBatch, system=prompts.SYSTEM, temperature=0.9
    )
    questions: list[HighlightQuestionOut] = []
    for raw in batch.questions:
        norm = _normalize_mcq(GeneratedMCQ(**raw.model_dump()))
        if norm is None:
            continue
        q, options, correct_index, explanation = norm
        questions.append(HighlightQuestionOut(question=q, options=options, correct_index=correct_index, explanation=explanation))
    if not questions:
        raise AIServiceError("Could not create a valid quiz from that text, please try a longer passage")
    random.shuffle(questions)
    return HighlightQuizOut(questions=questions[:count])


def ask_tutor(db: Session, question: str, page_id: int, language: str) -> str | None:
    course, title, page = _context(db, page_id)
    if page is None:
        return None
    return ai_service.generate_text(
        prompts.ask_prompt(question.strip(), page.content_md, language, course or "", title or ""),
        system=prompts.SYSTEM,
        temperature=0.5,
    ).strip()
