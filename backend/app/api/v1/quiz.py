from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.course import Course, Page
from app.models.quiz import QuizAttempt
from app.models.user import User
from app.schemas.quiz import QuizHistoryItem, QuizQuestionOut, QuizStartIn, QuizStartOut, QuizSubmitIn, QuizSubmitOut
from app.services import quiz_service
from app.services.quiz_service import QuizError

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/start", response_model=QuizStartOut)
def start_quiz(payload: QuizStartIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Starts a test. Questions are always ones this user has never seen; difficulty adapts to their level."""
    course = db.scalar(select(Course).where(Course.slug == payload.course_slug, Course.is_published.is_(True)))
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    page = None
    if payload.page_id is not None:
        page = db.get(Page, payload.page_id)
        if page is None or page.module.course_id != course.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found in this course")
    try:
        attempt, questions = quiz_service.start_quiz(db, user, course, payload.count, page)
    except QuizError as exc:
        raise HTTPException(exc.status_code, exc.message)
    return QuizStartOut(
        attempt_id=attempt.id,
        course_slug=course.slug,
        difficulty=attempt.difficulty,
        questions=[
            QuizQuestionOut(id=q.id, question_text=q.question_text, options=q.options, difficulty=q.difficulty, topic=q.topic)
            for q in questions
        ],
    )


@router.post("/{attempt_id}/submit", response_model=QuizSubmitOut)
def submit_quiz(attempt_id: int, payload: QuizSubmitIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    answers = {a.question_id: a.selected_index for a in payload.answers}
    try:
        return quiz_service.submit_quiz(db, user, attempt_id, answers)
    except QuizError as exc:
        raise HTTPException(exc.status_code, exc.message)


@router.get("/history", response_model=list[QuizHistoryItem])
def quiz_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    attempts = db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id).order_by(QuizAttempt.id.desc()).limit(50)).all()
    return [
        QuizHistoryItem(
            attempt_id=a.id,
            course_id=a.course_id,
            difficulty=a.difficulty,
            score=a.score,
            total=a.total,
            submitted=bool((a.details or {}).get("submitted")),
            created_at=a.created_at,
        )
        for a in attempts
    ]
