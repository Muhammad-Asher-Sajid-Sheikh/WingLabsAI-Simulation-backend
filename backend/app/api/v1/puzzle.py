"""Daily Puzzle (Wordle-style). The answer is never sent until the game is over."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.puzzle import GuessIn, PuzzleOut, PuzzleStatsOut
from app.services import puzzle_service
from app.services.puzzle_service import PuzzleError

router = APIRouter(prefix="/puzzle", tags=["puzzle"])


@router.get("/today", response_model=PuzzleOut)
def today(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return puzzle_service.today(db, user)


@router.post("/guess", response_model=PuzzleOut)
def guess(payload: GuessIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return puzzle_service.guess(db, user, payload.guess)
    except PuzzleError as exc:
        raise HTTPException(exc.status_code, exc.detail)


@router.get("/stats", response_model=PuzzleStatsOut)
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return puzzle_service.stats(db, user)
