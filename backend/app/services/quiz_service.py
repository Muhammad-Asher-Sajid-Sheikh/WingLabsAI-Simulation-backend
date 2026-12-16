"""AI MCQ bank with a no-repeat guarantee.

How "never the same question twice" works:
1. Every generated question is stored in `questions` with a hash of its text (duplicates are rejected).
2. Every question served to a user is recorded in `user_seen_questions` (unique per user+question).
3. A new test only picks questions the user has NOT seen. If not enough exist, Gemini generates a fresh
   batch (told which questions already exist so it avoids them). So users always get new questions,
   and the bank grows over time, which also makes later tests fast.
"""
import random
import re

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.course import Course, Module, Page
from app.models.quiz import Question, QuizAttempt, UserSeenQuestion
from app.models.user import User
from app.prompts import mcq as prompts
from app.schemas.ai import GeneratedMCQ, MCQBatch
from app.services import ai_service, difficulty_service, points_service
from app.services.ai_service import AIServiceError
from app.utils.hashing import question_hash

_OPTION_PREFIX = re.compile(r"^\s*(?:[A-Da-d][\).:\-]|\([A-Da-d]\))\s+")


class QuizError(Exception):
    """Business-rule errors; routers turn them into HTTP errors."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ---------------------------------------------------------------- generation
def _normalize_mcq(raw: GeneratedMCQ) -> tuple[str, list[str], int, str] | None:
    """Validate one AI question; shuffle the options so the right answer is not always in the same slot."""
    question = raw.question.strip()
    options = [_OPTION_PREFIX.sub("", o).strip() for o in raw.options]
    if not question or len(options) != 4 or any(not o for o in options):
        return None
    if len({o.lower() for o in options}) != 4:
        return None
    if not 0 <= raw.correct_index < 4:
        return None
    correct = options[raw.correct_index]
    random.shuffle(options)
    return question, options, options.index(correct), raw.explanation.strip()


def generate_questions(db: Session, course: Course, difficulty: int, count: int, page: Page | None = None) -> int:
    """Ask Gemini for a batch of NEW questions and store them. Returns how many were added."""
    if page is not None:
        pages = [page] if page.content_md.strip() else []
    else:
        with_content = db.scalars(
            select(Page).join(Module, Module.id == Page.module_id).where(Module.course_id == course.id, Page.content_md != "")
        ).all()
        pages = random.sample(with_content, min(3, len(with_content)))
    if not pages:
        raise AIServiceError("This course has no lesson content yet, so questions cannot be generated")

    existing = db.scalars(
        select(Question.question_text)
        .where(Question.course_id == course.id, Question.difficulty == difficulty)
        .order_by(Question.id.desc())
        .limit(25)
    ).all()

    snippets = [(p.title, p.content_md[:1800]) for p in pages]
    batch = ai_service.generate_json(
        prompts.mcq_prompt(course.title, difficulty, count, snippets, list(existing)),
        MCQBatch,
        system=prompts.SYSTEM,
        temperature=0.9,
    )

    created = 0
    for raw in batch.questions:
        norm = _normalize_mcq(raw)
        if norm is None:
            continue
        text, options, correct_index, explanation = norm
        h = question_hash(text)
        if db.scalar(select(Question.id).where(Question.content_hash == h)) is not None:
            continue  # duplicate of something already in the bank
        source = pages[raw.page_index] if 0 <= raw.page_index < len(pages) else pages[0]
        db.add(
            Question(
                course_id=course.id,
                page_id=source.id,
                topic=source.title,
                difficulty=difficulty,
                question_text=text,
                options=options,
                correct_index=correct_index,
                explanation=explanation,
                content_hash=h,
            )
        )
        try:
            db.commit()
            created += 1
        except IntegrityError:  # another request inserted the same question a moment ago
            db.rollback()
    return created


def fill_bank(db: Session, course: Course, difficulty: int) -> int:
    """Pre-generate one batch for a difficulty level (used by the seed script)."""
    return generate_questions(db, course, difficulty, settings.QUESTION_BATCH_SIZE)


# ------------------------------------------------------------------ serving
def _pick_unseen(
    db: Session, user_id: int, course_id: int, difficulty: int, limit: int, page_id: int | None, exclude: list[int]
) -> list[Question]:
    if limit <= 0:
        return []
    seen = select(UserSeenQuestion.question_id).where(UserSeenQuestion.user_id == user_id)
    stmt = select(Question).where(
        Question.course_id == course_id, Question.difficulty == difficulty, Question.id.not_in(seen)
    )
    if page_id is not None:
        stmt = stmt.where(Question.page_id == page_id)
    if exclude:
        stmt = stmt.where(Question.id.not_in(exclude))
    return list(db.scalars(stmt.order_by(func.random()).limit(limit)).all())


def start_quiz(db: Session, user: User, course: Course, count: int | None = None, page: Page | None = None) -> tuple[QuizAttempt, list[Question]]:
    count = count or settings.QUIZ_QUESTIONS_PER_TEST
    difficulty = difficulty_service.difficulty_for_user(db, user)
    page_id = page.id if page else None

    selected: list[Question] = _pick_unseen(db, user.id, course.id, difficulty, count, page_id, [])

    gen_error: AIServiceError | None = None
    if len(selected) < count:
        try:
            generate_questions(db, course, difficulty, max(count, settings.QUESTION_BATCH_SIZE), page)
        except AIServiceError as exc:
            gen_error = exc
        selected += _pick_unseen(db, user.id, course.id, difficulty, count - len(selected), page_id, [q.id for q in selected])

    if len(selected) < count:  # still short: borrow unseen questions from neighbouring difficulties
        for d in sorted({1, 2, 3, 4, 5} - {difficulty}, key=lambda x: abs(x - difficulty)):
            selected += _pick_unseen(db, user.id, course.id, d, count - len(selected), page_id, [q.id for q in selected])
            if len(selected) >= count:
                break

    if not selected:
        if gen_error is not None:
            raise gen_error
        raise QuizError("You have answered every available question here. Check back soon for new ones!", 409)

    random.shuffle(selected)
    for q in selected:
        db.add(UserSeenQuestion(user_id=user.id, question_id=q.id))
    attempt = QuizAttempt(
        user_id=user.id,
        course_id=course.id,
        difficulty=difficulty,
        score=0,
        total=len(selected),
        details={"question_ids": [q.id for q in selected], "submitted": False, "page_id": page_id},
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise QuizError("Could not start the quiz, please try again", 409)
    db.refresh(attempt)
    return attempt, selected


# ------------------------------------------------------------------ grading
def submit_quiz(db: Session, user: User, attempt_id: int, answers: dict[int, int]) -> dict:
    # Lock the row: a double-click waits here, then sees 'submitted' and is rejected (no double points).
    attempt = db.scalar(select(QuizAttempt).where(QuizAttempt.id == attempt_id).with_for_update().execution_options(populate_existing=True))
    if attempt is None or attempt.user_id != user.id:
        raise QuizError("Quiz attempt not found", 404)
    details = dict(attempt.details or {})
    if details.get("submitted"):
        db.rollback()  # release the row lock
        raise QuizError("This quiz was already submitted", 409)

    question_ids: list[int] = details.get("question_ids", [])
    unknown = set(answers) - set(question_ids)
    if unknown:
        db.rollback()
        raise QuizError(f"Answers contain questions that are not part of this quiz: {sorted(unknown)}", 422)

    questions = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(question_ids))).all()}
    seen_rows = {
        s.question_id: s
        for s in db.scalars(
            select(UserSeenQuestion).where(UserSeenQuestion.user_id == user.id, UserSeenQuestion.question_id.in_(question_ids))
        ).all()
    }

    results, score = [], 0
    for qid in question_ids:
        q = questions[qid]
        selected = answers.get(qid)
        correct = selected is not None and selected == q.correct_index
        score += 1 if correct else 0
        if qid in seen_rows:
            seen_rows[qid].was_correct = correct
        results.append(
            {
                "question_id": qid,
                "question_text": q.question_text,
                "options": q.options,
                "selected_index": selected,
                "correct_index": q.correct_index,
                "is_correct": correct,
                "explanation": q.explanation,
            }
        )

    total = len(question_ids)
    attempt.score = score
    attempt.total = total
    details["submitted"] = True
    details["answers"] = {str(k): v for k, v in answers.items()}
    attempt.details = details  # reassign so SQLAlchemy notices the JSON change

    points = points_service.award_points(db, user, score * settings.QUIZ_POINTS_PER_CORRECT, "quiz", ref_id=attempt.id)
    db.commit()
    db.refresh(user)

    return {
        "attempt_id": attempt.id,
        "score": score,
        "total": total,
        "percent": int(round(100 * score / total)) if total else 0,
        "points_awarded": points,
        "total_points": user.total_points,
        "difficulty": attempt.difficulty,
        "next_difficulty": difficulty_service.difficulty_for_user(db, user),
        "results": results,
    }
