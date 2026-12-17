"""Time-travel scenarios: the AI judges the parts, the server decides the result."""
import random
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.time_travel_scenarios import BY_ID, SCENARIOS, TOPICS
from app.models.simulation import TimeTravelAttempt, TimeTravelSession
from app.models.user import User
from app.prompts import time_travel as prompts
from app.schemas.time_travel import AttemptOut, SessionOut, TimeTravelEvaluation, TopicOut
from app.services import ai_service

PASS_TOTAL = 60
MIN_CAUSE = 20
MIN_SOLUTION = 20
MAX_ATTEMPTS = 3
LESSON_DIR = Path(__file__).resolve().parents[1] / "agent" / "db" / "data"

TASK = (
    "You have travelled back in time to just before this accident. What went wrong, and what will you do "
    "to prevent it? Cancelling or not flying the plane is not an accepted answer."
)


SAFE_HINT = {
    "english": 'Not solved yet. Look closely at this clue and ask yourself why it matters: "{clue}"',
    "roman_urdu": 'Abhi solve nahi hua. Is clue par ghor karein aur sochein ke yeh kyun important hai: "{clue}"',
}


def _safe_feedback(scenario: dict, feedback: str, language: str, attempt: int) -> str:
    """Replace feedback that names the cause with a hint taken from the clues."""
    if not any(re.search(rf"\b(?:{p})", feedback, re.IGNORECASE) for p in scenario["spoilers"]):
        return feedback
    clue = scenario["clues"][(attempt - 1) % len(scenario["clues"])]
    return SAFE_HINT[language].format(clue=clue)


class SessionFinished(Exception):
    """The session is solved or out of attempts."""


def list_topics() -> list[TopicOut]:
    return [TopicOut(topic=key, title=value["title"]) for key, value in TOPICS.items()]


def _session_out(session: TimeTravelSession) -> SessionOut:
    s = BY_ID[session.scenario_id]
    # Built field by field so "secret" can never leak.
    return SessionOut(
        session_id=session.id, topic=session.topic, year=s["year"], title=s["title"], story=s["story"],
        weather=s["weather"], clues=s["clues"], task=TASK,
        attempts_used=session.attempts_used, attempts_left=MAX_ATTEMPTS - session.attempts_used,
    )


def _pick_scenario(db: Session, user_id: int, topic: str) -> str:
    """Random, preferring scenarios this student has not had; never the same one twice in a row."""
    ids = [s["id"] for s in SCENARIOS if s["topic"] == topic]
    seen = list(db.scalars(
        select(TimeTravelSession.scenario_id)
        .where(TimeTravelSession.user_id == user_id, TimeTravelSession.topic == topic)
        .order_by(TimeTravelSession.id)
    ))
    fresh = [i for i in ids if i not in seen]
    return random.choice(fresh or [i for i in ids if i != seen[-1]] or ids)


def start(db: Session, user_id: int, topic: str) -> SessionOut | None:
    if topic not in TOPICS:
        return None
    # Lock the user so a double click cannot open two sessions (PostgreSQL; ignored by SQLite).
    db.execute(select(User.id).where(User.id == user_id).with_for_update())

    session = db.scalar(select(TimeTravelSession).where(
        TimeTravelSession.user_id == user_id,
        TimeTravelSession.topic == topic,
        TimeTravelSession.finished.is_(False),
    ))
    # Pressing Start again returns the same open case, so students cannot reroll to browse scenarios.
    if session is None or session.scenario_id not in BY_ID:
        if session is not None:
            session.finished = True
        session = TimeTravelSession(user_id=user_id, topic=topic, scenario_id=_pick_scenario(db, user_id, topic))
        db.add(session)
    db.commit()
    db.refresh(session)
    return _session_out(session)


def submit_attempt(
    db: Session, user_id: int, session_id: int, answer: str, language: str, input_mode: str
) -> AttemptOut | None:
    session = db.get(TimeTravelSession, session_id)
    if session is None or session.user_id != user_id or session.scenario_id not in BY_ID:
        return None
    if session.finished:
        raise SessionFinished

    scenario = BY_ID[session.scenario_id]
    lesson = (LESSON_DIR / TOPICS[scenario["topic"]]["lesson"]).read_text(encoding="utf-8")
    result = ai_service.generate_json(
        prompts.evaluation_prompt(scenario, lesson, answer, language),
        TimeTravelEvaluation,
        system=prompts.SYSTEM,
        temperature=0.2,
    )

    cancelled = result.cancels_flight
    cause = 0 if cancelled else result.cause_score
    solution = 0 if cancelled else result.solution_score
    reasoning = 0 if cancelled else result.reasoning_score
    score = cause + solution + reasoning
    prevented = not cancelled and score >= PASS_TOTAL and cause >= MIN_CAUSE and solution >= MIN_SOLUTION

    # Re-read under a lock: another request may have used an attempt while the AI was grading.
    db.refresh(session, with_for_update=True)
    if session.finished:
        db.rollback()
        raise SessionFinished
    session.attempts_used += 1
    session.finished = prevented or session.attempts_used >= MAX_ATTEMPTS

    row = TimeTravelAttempt(
        user_id=user_id,
        scenario_id=scenario["id"],
        answer=answer,
        input_mode=input_mode,
        score=score,
        accident_prevented=prevented,
        evaluation=result.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    reveal = session.finished
    return AttemptOut(
        id=row.id,
        scenario_id=scenario["id"],
        attempt_number=session.attempts_used,
        attempts_left=0 if reveal else MAX_ATTEMPTS - session.attempts_used,
        session_finished=reveal,
        input_mode=input_mode,
        score=score,
        cause_score=cause,
        solution_score=solution,
        reasoning_score=reasoning,
        accident_prevented=prevented,
        cancelled_flight=cancelled,
        feedback=result.feedback if reveal else _safe_feedback(scenario, result.feedback, language, session.attempts_used),
        missed_points=result.missed_points if reveal else [],
        actual_cause=scenario["secret"]["root_cause"] if reveal else None,
        recommended_solutions=scenario["secret"]["solutions"] if reveal else None,
        created_at=row.created_at,
    )


def history(db: Session, user_id: int) -> list[TimeTravelAttempt]:
    return list(
        db.scalars(
            select(TimeTravelAttempt)
            .where(TimeTravelAttempt.user_id == user_id)
            .order_by(TimeTravelAttempt.id.desc())
            .limit(50)
        )
    )