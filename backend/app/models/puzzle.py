from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.time import utcnow


class PuzzlePlay(Base):
    """One student's game for one day. The answer is copied here so later edits to the word bank
    cannot change a game that was already played."""

    __tablename__ = "puzzle_plays"
    __table_args__ = (UniqueConstraint("user_id", "puzzle_date", name="uq_puzzle_user_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    puzzle_date: Mapped[date] = mapped_column(Date)
    answer: Mapped[str] = mapped_column(String(20))
    guesses: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(10), default="playing")  # playing | won | lost
    points_awarded: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
