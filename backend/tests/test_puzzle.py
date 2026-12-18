"""Daily Puzzle tests. No AI is involved; the calendar day is controlled by the `day` fixture."""
from datetime import date

import pytest
from sqlalchemy import select

from app.data.puzzle_words import CLUES_PER_WORD, WORDS
from app.models.progress import PointsLedger
from app.models.user import User
from app.services import puzzle_service as service

BASE = "/api/v1/puzzle"
DAY1 = date(2026, 3, 10)  # puzzle number 69


class Calendar:
    value = DAY1


@pytest.fixture
def day(monkeypatch):
    Calendar.value = DAY1
    monkeypatch.setattr(service, "today_in_tz", lambda tz: Calendar.value)
    return Calendar


def answer_of(d=DAY1) -> str:
    return service.word_for(d)["answer"]


def wrong(n: int, length: int) -> str:
    """The n-th different wrong guess of the right length."""
    return "Q" * (length - 1) + chr(65 + n)


def today(client, auth):
    r = client.get(f"{BASE}/today", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def guess(client, auth, word):
    return client.post(f"{BASE}/guess", json={"guess": word}, headers=auth)


# ---------- word bank ----------

def test_word_bank_is_valid():
    answers = [w["answer"] for w in WORDS]
    assert len(set(answers)) == len(answers)
    for w in WORDS:
        assert w["answer"].isalpha() and w["answer"].isupper() and w["answer"].isascii(), w["answer"]
        assert 5 <= len(w["answer"]) <= 9, w["answer"]
        assert w["category"]
        assert len(w["clues"]) == CLUES_PER_WORD == 4
        for clue in w["clues"]:
            assert clue.strip() and w["answer"].lower() not in clue.lower(), (w["answer"], clue)


def test_every_word_comes_up_once_before_any_repeats():
    from datetime import timedelta

    days = [DAY1 + timedelta(days=i) for i in range(len(WORDS))]
    assert len({answer_of(d) for d in days}) == len(WORDS)
    assert answer_of(DAY1) == answer_of(DAY1 + timedelta(days=len(WORDS)))


# ---------- letter rules ----------

@pytest.mark.parametrize("guess_word,answer,expected", [
    ("VIVID", "CIVIC", ["absent", "correct", "correct", "correct", "absent"]),
    ("LLAMA", "ALLOY", ["present", "correct", "present", "absent", "absent"]),
    ("FLOOR", "ROBOT", ["absent", "absent", "present", "correct", "present"]),
    ("STACK", "STACK", ["correct"] * 5),
    ("ZZZZZ", "STACK", ["absent"] * 5),
])
def test_letter_states(guess_word, answer, expected):
    assert service.letter_states(guess_word, answer) == expected


def test_squares():
    assert service._square("STACK", "STACK", ["correct"] * 5) == "🟩"
    assert service._square("STAZZ", "STACK", ["correct"] * 3 + ["absent"] * 2) == "🟨"  # 3 of 5 = 60%
    assert service._square("SZZZZ", "STACK", ["correct"] + ["absent"] * 4) == "🟥"


# ---------- reading the board ----------

def test_every_endpoint_needs_login(client):
    assert client.get(f"{BASE}/today").status_code == 401
    assert client.post(f"{BASE}/guess", json={"guess": "STACK"}).status_code == 401
    assert client.get(f"{BASE}/stats").status_code == 401


def test_fresh_board(client, auth, day):
    p = today(client, auth)
    answer = answer_of()
    assert p["puzzle_date"] == "2026-03-10" and p["puzzle_number"] == 69
    assert p["length"] == len(answer) and p["revealed"] == [None] * len(answer)
    assert p["category"] == service.word_for(DAY1)["category"]
    assert p["clues"] == service.word_for(DAY1)["clues"][:1] and p["total_clues"] == 4
    assert p["guesses"] == [] and p["max_guesses"] == 6 and p["guesses_left"] == 6
    assert p["status"] == "playing" and p["points_awarded"] == 0 and p["potential_points"] == 10
    assert p["answer"] is None and p["share_text"] is None and p["last_guess_correct"] is None
    assert p["points_just_awarded"] == 0 and p["total_points"] == 0 and p["current_streak"] == 0
    assert 1 <= p["seconds_until_next"] <= 86400


def test_answer_is_not_leaked_while_playing(client, auth, day):
    answer = answer_of()
    assert answer not in client.get(f"{BASE}/today", headers=auth).text
    r = guess(client, auth, wrong(0, len(answer)))
    assert answer not in r.text and r.json()["answer"] is None


def test_everyone_gets_the_same_word_but_separate_games(client, auth, auth2, day):
    answer = answer_of()
    guess(client, auth, wrong(0, len(answer)))
    assert len(today(client, auth)["guesses"]) == 1
    other = today(client, auth2)
    assert other["guesses"] == [] and other["length"] == len(answer)


def test_each_timezone_gets_its_own_day(client, auth, auth2, db):
    for email, tz in (("maira@example.com", "Pacific/Kiritimati"), ("second@example.com", "Etc/GMT+12")):
        db.scalars(select(User).where(User.email == email)).one().timezone = tz
    db.commit()
    assert today(client, auth)["puzzle_date"] != today(client, auth2)["puzzle_date"]


# ---------- playing ----------

def test_win_on_first_guess(client, auth, day, db):
    answer = answer_of()
    r = guess(client, auth, answer)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["status"] == "won" and p["last_guess_correct"] is True
    assert p["points_awarded"] == 10 and p["points_just_awarded"] == 10 and p["total_points"] == 10
    assert p["answer"] == answer and p["guesses_left"] == 0 and p["potential_points"] == 0
    assert p["revealed"] == list(answer) and p["current_streak"] == 1
    assert p["share_text"] == "WingLabs Daily Puzzle #69 1/6\n🟩"
    ledger = db.scalars(select(PointsLedger)).all()
    assert [(x.points, x.reason) for x in ledger] == [(10, "puzzle")]
    profile = client.get("/api/v1/profile", headers=auth).json()
    assert profile["total_points"] == 10 and profile["current_streak"] == 1


def test_points_fall_with_every_guess_and_clues_unlock(client, auth, day):
    answer = answer_of()
    n = len(answer)
    clues = service.word_for(DAY1)["clues"]
    for i in range(3):
        p = guess(client, auth, wrong(i, n)).json()
        assert p["status"] == "playing" and p["last_guess_correct"] is False
        assert p["clues"] == clues[: i + 2] and p["potential_points"] == [8, 6, 4][i]
    p = guess(client, auth, answer).json()
    assert p["status"] == "won" and p["points_awarded"] == 4 and p["share_text"].startswith("WingLabs Daily Puzzle #69 4/6\n")
    assert p["share_text"].endswith("🟩") and len(p["guesses"]) == 4


def test_clues_never_go_past_four(client, auth, day):
    n = len(answer_of())
    for i in range(5):
        p = guess(client, auth, wrong(i, n)).json()
    assert len(p["clues"]) == 4 and p["potential_points"] == 2 and p["guesses_left"] == 1


def test_lose_after_six_wrong_guesses(client, auth, day, db):
    answer = answer_of()
    n = len(answer)
    for i in range(6):
        p = guess(client, auth, wrong(i, n)).json()
    assert p["status"] == "lost" and p["answer"] == answer and p["guesses_left"] == 0
    assert p["points_awarded"] == 0 and p["total_points"] == 0 and p["current_streak"] == 0
    assert p["share_text"].startswith("WingLabs Daily Puzzle #69 X/6\n")
    assert db.scalars(select(PointsLedger)).all() == []
    assert guess(client, auth, answer).status_code == 409


def test_cannot_play_again_after_winning_and_points_are_not_doubled(client, auth, day):
    answer = answer_of()
    guess(client, auth, answer)
    r = guess(client, auth, answer)
    assert r.status_code == 409 and r.json()["detail"] == "You already finished today's puzzle."
    assert client.get("/api/v1/profile", headers=auth).json()["total_points"] == 10


def test_guess_rules(client, auth, day):
    answer = answer_of()
    n = len(answer)
    r = guess(client, auth, "A" * (n + 1))
    assert r.status_code == 422 and r.json()["detail"] == f"Your guess must be exactly {n} letters."
    assert guess(client, auth, "").status_code == 422
    assert guess(client, auth, "1234 !!").status_code == 422
    assert guess(client, auth, "x" * 65).status_code == 422
    assert client.post(f"{BASE}/guess", json={}, headers=auth).status_code == 422

    assert guess(client, auth, wrong(0, n)).status_code == 200
    r = guess(client, auth, wrong(0, n))
    assert r.status_code == 409 and r.json()["detail"] == "You already tried that word."
    assert len(today(client, auth)["guesses"]) == 1   # failed guesses use no attempt


def test_guess_is_cleaned_up_like_the_app_does(client, auth, day):
    answer = answer_of()
    messy = " ".join(answer.lower()) + "!"   # "s t a c k !"
    p = guess(client, auth, messy).json()
    assert p["status"] == "won"


def test_board_shows_letter_states_and_revealed_letters(client, auth, day):
    answer = answer_of()
    n = len(answer)
    first = answer[0] + "Q" * (n - 1)
    p = guess(client, auth, first).json()
    row = p["guesses"][0]
    assert row["guess"] == first and row["letters"][0] == "correct" and len(row["letters"]) == n
    assert p["revealed"][0] == answer[0] and p["revealed"][1:] == [None] * (n - 1)
    assert today(client, auth)["guesses"] == p["guesses"]


# ---------- stats and streaks ----------

def test_stats_start_empty(client, auth, day):
    assert client.get(f"{BASE}/stats", headers=auth).json() == {
        "played": 0, "won": 0, "win_rate": 0, "current_streak": 0, "best_streak": 0,
        "distribution": {str(i): 0 for i in range(1, 7)}, "total_points": 0,
    }


def test_unfinished_games_do_not_count(client, auth, day):
    guess(client, auth, wrong(0, len(answer_of())))
    assert client.get(f"{BASE}/stats", headers=auth).json()["played"] == 0


def test_stats_after_a_win_and_a_loss(client, auth, day):
    n = len(answer_of())
    guess(client, auth, wrong(0, n))
    guess(client, auth, answer_of())                      # day 1: won in 2 guesses (+8)
    Calendar.value = date(2026, 3, 11)
    for i in range(6):
        guess(client, auth, wrong(i, len(answer_of(Calendar.value))))   # day 2: lost
    s = client.get(f"{BASE}/stats", headers=auth).json()
    assert (s["played"], s["won"], s["win_rate"]) == (2, 1, 50)
    assert s["distribution"]["2"] == 1 and sum(s["distribution"].values()) == 1
    assert s["total_points"] == 8 and s["current_streak"] == 0 and s["best_streak"] == 1


def test_win_streak_grows_survives_an_unplayed_morning_and_resets(client, auth, day):
    for d in (10, 11, 12):
        Calendar.value = date(2026, 3, d)
        p = guess(client, auth, answer_of(Calendar.value)).json()
    assert p["current_streak"] == 3

    Calendar.value = date(2026, 3, 13)                    # new day, not played yet: streak still alive
    assert today(client, auth)["current_streak"] == 3
    assert client.get(f"{BASE}/stats", headers=auth).json()["current_streak"] == 3

    Calendar.value = date(2026, 3, 14)                    # a whole day was skipped: streak is broken
    assert today(client, auth)["current_streak"] == 0
    p = guess(client, auth, answer_of(Calendar.value)).json()
    assert p["current_streak"] == 1
    s = client.get(f"{BASE}/stats", headers=auth).json()
    assert (s["current_streak"], s["best_streak"], s["won"]) == (1, 3, 4)


def test_stats_are_private(client, auth, auth2, day):
    guess(client, auth, answer_of())
    assert client.get(f"{BASE}/stats", headers=auth2).json()["played"] == 0
