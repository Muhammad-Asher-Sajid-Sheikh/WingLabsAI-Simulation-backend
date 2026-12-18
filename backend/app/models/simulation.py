from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.time import utcnow


class SimulationScore(Base):
    """One row per score posted by the Unity airplane simulation (history is kept, nothing is overwritten)."""

    __tablename__ = "simulation_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # Snapshot of who played at that moment (so old scores still read correctly if the profile changes later).
    player_name: Mapped[str] = mapped_column(String(120))
    player_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    score: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationResult(Base):
    """One AI-evaluated result from a Unity simulation attempt."""

    __tablename__ = "simulation_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    score: Mapped[float] = mapped_column(Float)
    notes: Mapped[str] = mapped_column(String(5000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
    )


class SimulationScenarioResult(Base):
    """A Unity/external-client result for one of the numbered simulation scenarios."""

    __tablename__ = "simulation_scenario_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    scenario_id: Mapped[int] = mapped_column(Integer)
    score: Mapped[float] = mapped_column(Float)
    notes: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
    )


class TimeTravelAttempt(Base):
    """One graded answer to a time-travel accident scenario (history is kept)."""

    __tablename__ = "time_travel_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scenario_id: Mapped[str] = mapped_column(String(60), index=True)
    answer: Mapped[str] = mapped_column(Text)
    input_mode: Mapped[str] = mapped_column(String(10))  # "text" or "voice"
    score: Mapped[int] = mapped_column(Integer)
    accident_prevented: Mapped[bool] = mapped_column(Boolean)
    evaluation: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TimeTravelSession(Base):
    """A scenario a student has started. It stays open until solved or out of attempts."""

    __tablename__ = "time_travel_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    topic: Mapped[str] = mapped_column(String(60))
    scenario_id: Mapped[str] = mapped_column(String(60))
    attempts_used: Mapped[int] = mapped_column(Integer, default=0)
    finished: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
