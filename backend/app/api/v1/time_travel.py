"""Time-travel accident scenarios: press Start, read the case, answer by text or voice, get graded."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.ratelimit import limit_ai_calls
from app.db.session import get_db
from app.models.user import User
from app.schemas.time_travel import (
    AttemptHistoryOut,
    AttemptIn,
    AttemptOut,
    SessionOut,
    StartIn,
    TopicOut,
    TranscriptOut,
)
from app.services import ai_service, time_travel_service

router = APIRouter(prefix="/simulation/time-travel", tags=["time-travel"])

MAX_AUDIO_BYTES = 8 * 1024 * 1024
ALLOWED_AUDIO = {
    "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp3", "audio/mp4", "audio/m4a",
    "audio/x-m4a", "audio/aac", "audio/ogg", "audio/flac", "audio/webm",
}
_MIME_ALIASES = {"audio/x-wav": "audio/wav", "audio/x-m4a": "audio/m4a"}


@router.get("/topics", response_model=list[TopicOut])
def list_topics(user: User = Depends(get_current_user)):
    return time_travel_service.list_topics()


@router.post("/start", response_model=SessionOut)
def start(payload: StartIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """The only way to see a scenario."""
    session = time_travel_service.start(db, user.id, payload.topic)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Topic not found")
    return session


@router.post("/sessions/{session_id}/attempts", response_model=AttemptOut, status_code=status.HTTP_201_CREATED)
def submit_attempt(
    session_id: int,
    payload: AttemptIn,
    db: Session = Depends(get_db),
    user: User = Depends(limit_ai_calls),
):
    try:
        result = time_travel_service.submit_attempt(
            db, user.id, session_id, payload.answer, payload.language, payload.input_mode
        )
    except time_travel_service.SessionFinished:
        raise HTTPException(status.HTTP_409_CONFLICT, "This case is finished, press Start for a new one")
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    return result


@router.get("/attempts", response_model=list[AttemptHistoryOut])
def my_attempts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [
        AttemptHistoryOut.model_validate(row, from_attributes=True)
        for row in time_travel_service.history(db, user.id)
    ]


@router.post("/transcribe", response_model=TranscriptOut)
def transcribe(audio: UploadFile = File(...), user: User = Depends(limit_ai_calls)):
    """Voice to text. The client shows the text, lets the student fix it, then submits it as an attempt."""
    # Browsers send e.g. "audio/webm;codecs=opus"
    mime = (audio.content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_AUDIO:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"Unsupported audio type: {mime or 'unknown'}")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(422, "The audio file is empty")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio is too large (max 8 MB)")

    text = ai_service.transcribe_audio(data, _MIME_ALIASES.get(mime, mime)).strip()
    if not text or "[NO_SPEECH]" in text:
        raise HTTPException(422, "No speech was detected, please record again")
    return TranscriptOut(text=text)
