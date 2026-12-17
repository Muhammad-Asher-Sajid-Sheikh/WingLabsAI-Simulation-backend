# API guide for the frontend

Base URL: `http://localhost:8000/api/v1` (interactive docs: `http://localhost:8000/docs`).
Send the token as `Authorization: Bearer <access_token>`. Everything below needs a token unless marked **public**.
Errors always look like `{"detail": "message"}`. Status 503 = the AI service is down/rate limited (show a friendly retry message).

## Account
| Call | Notes |
|---|---|
| `POST /auth/register` `{email, full_name, password(min 8), timezone?}` | returns `{access_token}` |
| `POST /auth/login` `{email, password}` | returns `{access_token}` |
| `GET /profile` | `full_name, total_points, current_streak, longest_streak, active_today, difficulty_level (1-5), level_name` |
| `PATCH /profile` `{full_name?, timezone?}` | the certificate uses `full_name` |

## Learning (W3Schools style)
| Call | Notes |
|---|---|
| `GET /courses` **public** | list with `total_pages, completed_pages, progress_percent` (progress only if a token is sent) |
| `GET /courses/{slug}` **public** | modules > pages with `is_read` flags |
| `GET /courses/pages/{id}` **public** | `content_md` (Markdown, render it), `prev_page_id`, `next_page_id` |
| `POST /progress/pages/{id}/read` | call when the user finishes a page (e.g. clicks "Next"). Returns `points_awarded` (2 the first time, then 0), `total_points`, `current_streak`, `course_completed`, `completion_bonus`. Use it for the "+2" animation |
| `GET /progress/summary` | points, streak, level, per-course progress |
| `GET /progress/activity?days=30` | `[{day, points}]` for a streak calendar |
| `GET /progress/leaderboard?limit=10` **public** | `is_me` marks the current user when a token is sent |

## Highlight buttons (body: `{text, page_id?, language?}`, `language` = `english` or `roman_urdu`)
| Button | Call | Response |
|---|---|---|
| Explain with analogy | `POST /ai/analogy` | `{result}` (text) |
| Give another example | `POST /ai/example` | `{result}` (Markdown; a new example each click) |
| Take a quiz | `POST /ai/quiz-from-text` | `{questions:[{question, options[4], correct_index, explanation}]}` (check answers in the UI) |
| Ask the tutor | `POST /ai/ask` `{question, page_id, language?}` | `{result}` |
Limit: 12 AI calls per minute per user; the 13th returns 429 with a `Retry-After` header.

## Tests (MCQs, never repeat for a user)
1. `POST /quiz/start` `{course_slug, page_id?, count?}` returns `{attempt_id, difficulty, questions:[{id, question_text, options[4], difficulty, topic}]}` (no answers inside)
2. `POST /quiz/{attempt_id}/submit` `{answers:[{question_id, selected_index}]}` returns `score, total, percent, points_awarded, total_points, next_difficulty, results[{..., correct_index, is_correct, explanation}]`
3. `GET /quiz/history`
Starting a quiz can take a few seconds when Gemini has to write new questions: show a loading state.

## Certificates
| Call | Notes |
|---|---|
| `GET /certificates/eligibility/{course_slug}` | `eligible, completed_pages, total_pages, already_issued` |
| `POST /certificates/{course_slug}` | issues it (403 if the course is not finished; safe to call twice) |
| `GET /certificates` | my certificates |
| `GET /certificates/{code}/pdf` | PDF file. Fetch with the auth header and download the blob |
| `GET /certificates/verify/{code}` **public** | `{valid, recipient_name, course_title, issued_at}` |

## Project labs
| Call | Notes |
|---|---|
| `GET /projects?course_slug=` | `title, brief (Markdown), rubric, difficulty` |
| `POST /projects/{id}/submit` `{notes (min 10 chars), repo_url?}` | AI review runs immediately: `ai_score` 0-100, `ai_feedback` (Markdown), `points_awarded`. If `status` is `submitted` the AI was busy: call `POST /projects/submissions/{id}/review` again |
| `GET /projects/{id}/submissions` | my previous attempts |

## Time-travel scenarios (token required)
| Call | Notes |
|---|---|
| `GET /simulation/time-travel/topics` | `[{topic, title}]` |
| `POST /simulation/time-travel/start` `{topic}` | `session_id, title, year, story, weather, clues, task, attempts_left`. The only way to see a case; calling again returns the same open case |
| `POST /simulation/time-travel/transcribe` | multipart field `audio` (wav, mp3, m4a, mp4, aac, ogg, flac, webm; max 8 MB) returns `{text}`. Show it so the student can correct it |
| `POST /simulation/time-travel/sessions/{session_id}/attempts` `{answer (20-4000 chars), language?, input_mode?}` | `score` 0-100, `accident_prevented`, `feedback`, `attempts_left`, `session_finished`. Cause and solutions are null until finished (solved or 3 attempts); then 409 |
| `GET /simulation/time-travel/attempts` | my last 50 attempts |
Attempts and transcription share the per-user AI rate limit.
