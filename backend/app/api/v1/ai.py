from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.ratelimit import limit_ai_calls
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai import AskIn, HighlightIn, HighlightQuizOut, TextResultOut
from app.services import highlight_service

router = APIRouter(prefix="/ai", tags=["ai"])
# All endpoints need a logged-in user and are rate limited per user (protects the Gemini quota).


@router.post("/analogy", response_model=TextResultOut)
def analogy(payload: HighlightIn, db: Session = Depends(get_db), user: User = Depends(limit_ai_calls)):
    """Button: 'Explain with analogy' on highlighted text."""
    return TextResultOut(result=highlight_service.explain_with_analogy(db, payload.text, payload.language, payload.page_id))


@router.post("/example", response_model=TextResultOut)
def example(payload: HighlightIn, db: Session = Depends(get_db), user: User = Depends(limit_ai_calls)):
    """Button: 'Give another example'. Every click produces a fresh example."""
    return TextResultOut(result=highlight_service.give_example(db, payload.text, payload.language, payload.page_id))


@router.post("/quiz-from-text", response_model=HighlightQuizOut)
def quiz_from_text(payload: HighlightIn, db: Session = Depends(get_db), user: User = Depends(limit_ai_calls)):
    """Button: 'Take a quiz'. 3 quick MCQs about the highlighted passage (answers included for instant feedback)."""
    return highlight_service.quiz_from_text(db, payload.text, payload.language, payload.page_id)


@router.post("/ask", response_model=TextResultOut)
def ask(payload: AskIn, db: Session = Depends(get_db), user: User = Depends(limit_ai_calls)):
    """AI tutor: ask a question about the lesson you are reading."""
    answer = highlight_service.ask_tutor(db, payload.question, payload.page_id, payload.language)
    if answer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found")
    return TextResultOut(result=answer)
