from pydantic import BaseModel, Field


class GuessIn(BaseModel):
    guess: str = Field(max_length=64)


class GuessRowOut(BaseModel):
    guess: str
    letters: list[str]  # "correct" | "present" | "absent" for every letter
    square: str         # emoji used in the share text


class PuzzleOut(BaseModel):
    puzzle_date: str
    puzzle_number: int
    category: str
    length: int
    revealed: list[str | None]
    clues: list[str]
    total_clues: int
    guesses: list[GuessRowOut]
    max_guesses: int
    guesses_left: int
    status: str  # playing | won | lost
    points_awarded: int
    potential_points: int
    answer: str | None = None       # only once the game is over
    share_text: str | None = None   # only once the game is over
    last_guess_correct: bool | None = None  # only in the /guess reply
    points_just_awarded: int = 0
    total_points: int
    current_streak: int             # consecutive days with a win
    seconds_until_next: int


class PuzzleStatsOut(BaseModel):
    played: int
    won: int
    win_rate: int
    current_streak: int
    best_streak: int
    distribution: dict[str, int]
    total_points: int
