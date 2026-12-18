"""Daily Puzzle: one word a day, 6 guesses, clues unlock after wrong guesses, points for winning.

"Today" is the calendar day in the student's own timezone (like streaks), so the countdown to the
next puzzle matches their real midnight.
"""
import hashlib
import re
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.data.puzzle_words import CLUES_PER_WORD, WORDS
from app.models.puzzle import PuzzlePlay
from app.models.user import User
from app.schemas.puzzle import GuessRowOut, PuzzleOut, PuzzleStatsOut
from app.services import points_service
from app.utils.time import get_tz, today_in_tz, utcnow

EPOCH = date(2026, 1, 1)  # puzzle #1
MAX_GUESSES = 6
POINTS_BY_GUESS = {1: 10, 2: 8, 3: 6, 4: 4, 5: 3, 6: 2}

# Words come in a fixed "shuffled" order that visits every word once before repeating.
_ORDER = sorted(range(len(WORDS)), key=lambda i: hashlib.sha256(f"wing-puzzle-{i}".encode()).hexdigest())


class PuzzleError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail


def puzzle_number(day: date) -> int:
    return (day - EPOCH).days + 1


def word_for(day: date) -> dict:
    return WORDS[_ORDER[(puzzle_number(day) - 1) % len(WORDS)]]


def letter_states(guess: str, answer: str) -> list[str]:
    """Wordle rules, including repeated letters: a letter is 'present' only as many times as it is left over."""
    states = ["absent"] * len(guess)
    left: dict[str, int] = {}
    for g, a in zip(guess, answer):
        if g != a:
            left[a] = left.get(a, 0) + 1
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            states[i] = "correct"
        elif left.get(g, 0) > 0:
            states[i] = "present"
            left[g] -= 1
    return states


def _square(guess: str, answer: str, states: list[str]) -> str:
    if guess == answer:
        return "🟩"
    return "🟨" if states.count("correct") / len(answer) >= 0.6 else "🟥"


def _streaks(won_days: set[date], today: date, lost_today: bool = False) -> tuple[int, int]:
    best = run = 0
    prev: date | None = None
    for d in sorted(won_days):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    current = 0
    if lost_today:  # losing today's game breaks the streak straight away
        return 0, best
    d = today if today in won_days else today - timedelta(days=1)
    while d in won_days:
        current += 1
        d -= timedelta(days=1)
    return current, best


def _won_days(db: Session, user_id: int) -> set[date]:
    return set(db.scalars(select(PuzzlePlay.puzzle_date).where(PuzzlePlay.user_id == user_id, PuzzlePlay.status == "won")))


def _seconds_until_next(user: User) -> int:
    tz = get_tz(user.timezone)
    now = datetime.now(tz)
    midnight = datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=tz)
    return max(1, int((midnight - now).total_seconds()))


def _get_or_create_play(db: Session, user: User, day: date) -> PuzzlePlay:
    play = db.scalar(select(PuzzlePlay).where(PuzzlePlay.user_id == user.id, PuzzlePlay.puzzle_date == day))
    if play is not None:
        return play
    play = PuzzlePlay(user_id=user.id, puzzle_date=day, answer=word_for(day)["answer"], guesses=[], status="playing")
    db.add(play)
    try:
        db.commit()
    except IntegrityError:  # two requests created it at the same moment
        db.rollback()
        play = db.scalar(select(PuzzlePlay).where(PuzzlePlay.user_id == user.id, PuzzlePlay.puzzle_date == day))
    return play


def _view(db: Session, user: User, play: PuzzlePlay, last_correct: bool | None = None, just: int = 0) -> PuzzleOut:
    answer = play.answer
    entry = next((w for w in WORDS if w["answer"] == answer), None)
    category = entry["category"] if entry else ""
    clues = entry["clues"] if entry else []

    rows: list[GuessRowOut] = []
    revealed: list[str | None] = [None] * len(answer)
    for g in play.guesses:
        states = letter_states(g, answer)
        for i, s in enumerate(states):
            if s == "correct":
                revealed[i] = g[i]
        rows.append(GuessRowOut(guess=g, letters=states, square=_square(g, answer, states)))

    wrong = sum(1 for g in play.guesses if g != answer)
    shown = min(max(1 + wrong, 1), CLUES_PER_WORD)
    over = play.status != "playing"
    number = puzzle_number(play.puzzle_date)
    score = f"{len(play.guesses)}/{MAX_GUESSES}" if play.status == "won" else f"X/{MAX_GUESSES}"
    today = today_in_tz(user.timezone)
    streak, _ = _streaks(_won_days(db, user.id), today, lost_today=play.status == "lost" and play.puzzle_date == today)

    return PuzzleOut(
        puzzle_date=play.puzzle_date.isoformat(),
        puzzle_number=number,
        category=category,
        length=len(answer),
        revealed=revealed,
        clues=clues[:shown],
        total_clues=CLUES_PER_WORD,
        guesses=rows,
        max_guesses=MAX_GUESSES,
        guesses_left=0 if over else MAX_GUESSES - len(play.guesses),
        status=play.status,
        points_awarded=play.points_awarded,
        potential_points=0 if over else POINTS_BY_GUESS.get(len(play.guesses) + 1, 0),
        answer=answer if over else None,
        share_text=f"WingLabs Daily Puzzle #{number} {score}\n{''.join(r.square for r in rows)}" if over else None,
        last_guess_correct=last_correct,
        points_just_awarded=just,
        total_points=user.total_points,
        current_streak=streak,
        seconds_until_next=_seconds_until_next(user),
    )


def today(db: Session, user: User) -> PuzzleOut:
    play = _get_or_create_play(db, user, today_in_tz(user.timezone))
    return _view(db, user, play)


def guess(db: Session, user: User, word: str) -> PuzzleOut:
    play = _get_or_create_play(db, user, today_in_tz(user.timezone))
    db.refresh(play, with_for_update=True)  # one guess at a time per game (PostgreSQL; ignored by SQLite)

    if play.status != "playing":
        raise PuzzleError(409, "You already finished today's puzzle.")
    g = re.sub("[^A-Z]", "", word.upper())
    if len(g) != len(play.answer):
        raise PuzzleError(422, f"Your guess must be exactly {len(play.answer)} letters.")
    if g in play.guesses:
        raise PuzzleError(409, "You already tried that word.")

    play.guesses = [*play.guesses, g]
    correct = g == play.answer
    just = 0
    if correct or len(play.guesses) >= MAX_GUESSES:
        play.status = "won" if correct else "lost"
        play.finished_at = utcnow()
        if correct:
            just = POINTS_BY_GUESS[len(play.guesses)]
            play.points_awarded = just
            points_service.award_points(db, user, just, "puzzle", ref_id=play.id)
    db.commit()
    db.refresh(user)
    return _view(db, user, play, last_correct=correct, just=just)


def stats(db: Session, user: User) -> PuzzleStatsOut:
    plays = list(db.scalars(select(PuzzlePlay).where(PuzzlePlay.user_id == user.id, PuzzlePlay.status != "playing")))
    won = [p for p in plays if p.status == "won"]
    distribution = {str(i): 0 for i in range(1, MAX_GUESSES + 1)}
    for p in won:
        distribution[str(len(p.guesses))] += 1
    today = today_in_tz(user.timezone)
    lost_today = any(p.status == "lost" and p.puzzle_date == today for p in plays)
    current, best = _streaks({p.puzzle_date for p in won}, today, lost_today)
    return PuzzleStatsOut(
        played=len(plays),
        won=len(won),
        win_rate=round(100 * len(won) / len(plays)) if plays else 0,
        current_streak=current,
        best_streak=best,
        distribution=distribution,
        total_points=sum(p.points_awarded for p in plays),
    )
