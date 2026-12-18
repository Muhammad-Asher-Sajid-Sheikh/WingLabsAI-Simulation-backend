import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.ratelimit import limit_ai_calls
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai import AskIn, HighlightIn, HighlightQuizOut, TextResultOut
from app.schemas.lab import LabIn, LabOut
from app.services import highlight_service, lab_service
from app.services.ai_service import AIServiceError
from app.services.lab_service import LabError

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


def _prepare(db: Session, user: User, payload: LabIn):
    try:
        return lab_service.prepare(db, user, payload)
    except LabError as exc:
        raise HTTPException(exc.status_code, exc.detail)


@router.post("/lab", response_model=LabOut)
def lab(payload: LabIn, db: Session = Depends(get_db), user: User = Depends(limit_ai_calls)):
    """Study Lab, whole answer at once. Flashcards come as `cards`, the concept map as `tree`, the rest as `result`."""
    plan = _prepare(db, user, payload)
    return lab_service.run(plan)


def _line(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False) + "\n"


@router.post("/lab/stream")
def lab_stream(payload: LabIn, db: Session = Depends(get_db), user: User = Depends(limit_ai_calls)):
    """Study Lab, typed out as the AI writes. One JSON per line: {"t": "..."} pieces, then {"done": true}
    (or {"error": "..."}). A problem before the first piece is a normal HTTP error."""
    plan = _prepare(db, user, payload)
    if plan.kind != "text":
        raise HTTPException(422, "This tool does not stream, use /ai/lab")

    pieces = lab_service.stream(plan)
    first = next(pieces, None)  # an AI error here becomes a clean 503 because nothing was sent yet

    def body():
        try:
            if first is not None:
                yield _line({"t": first})
            for piece in pieces:
                yield _line({"t": piece})
            yield _line({"done": True})
        except AIServiceError:
            yield _line({"error": "The AI stopped answering. Please try again."})

    return StreamingResponse(
        body(), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )
