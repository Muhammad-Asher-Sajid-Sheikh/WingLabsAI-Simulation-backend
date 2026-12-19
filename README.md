# ✈️ WingLabs AI — Backend

**The FastAPI + PostgreSQL + Gemini backend behind WingLabs AI, an AI-powered learning platform that teaches by doing.**

One API serves the **React web app**, the **Flutter mobile app** and the **Unity 3D factory simulation**, so a student's account, points and scores stay in sync on every site.

> Built for the hackathon by Team WingLabs.

---

## Table of Contents

1. [What It Does](#what-it-does)
2. [Feature Overview](#feature-overview)
3. [Tech Stack](#tech-stack)
4. [Architecture](#architecture)
5. [Project Structure](#project-structure)
6. [Getting Started](#getting-started)
7. [Configuration](#configuration)
8. [Database and Migrations](#database-and-migrations)
9. [Seeding Demo Content](#seeding-demo-content)
10. [API Overview](#api-overview)
11. [Unity Simulation Integration](#unity-simulation-integration)
12. [How the Main Features Work](#how-the-main-features-work)
13. [Automated Tests](#automated-tests)
14. [Certificate Customisation](#certificate-customisation)
15. [Security and Reliability](#security-and-reliability)
16. [Deployment Notes](#deployment-notes)
17. [Team](#team)

---

## What It Does

WingLabs AI turns every course into an active experience. This backend provides:

- **Accounts:** email and password sign-up, Google sign-in, forgot, reset and change password.
- **LMS core:** courses, modules and lesson pages, reading progress, points, streaks, adaptive difficulty, leaderboard.
- **AI features powered by Gemini:** highlight helpers, ten Study Lab modes, non-repeating MCQs, project reviews, and graded time-travel scenarios with voice-to-text.
- **Games and simulation:** a daily word puzzle and score syncing for the Unity aircraft factory.
- **Recognition:** verified certificates with PDF download and QR code.

Interactive API docs are generated automatically at **http://localhost:8000/docs**.

---

## Feature Overview

| Feature | Where in the code |
|---|---|
| AI-generated lesson notes (W3Schools-style) | `services/notes_service.py`, `scripts/seed_courses.py` |
| Highlight buttons: analogy, another example, quick quiz, ask the tutor | `services/highlight_service.py`, `api/v1/ai.py` |
| **AI Study Lab** (tutor, learning path, flashcards, notes review, debate, concept map, teach back, reverse teacher, weakness detector, case study) | `services/lab_service.py`, `prompts/lab.py`, `api/v1/ai.py` |
| **MCQ generator** (non-repeating, with a per-user "seen" table) | `services/quiz_service.py`, `api/v1/quiz.py` |
| Adaptive difficulty (5 levels) | `services/difficulty_service.py` |
| Points, streaks, leaderboard, activity calendar | `services/points_service.py`, `streak_service.py`, `progress_service.py` |
| **Time to Travel** scenarios with Gemini grading and voice input | `services/time_travel_service.py`, `prompts/time_travel.py`, `data/time_travel_scenarios.py` |
| **Daily Puzzle** (Wordle-style) | `services/puzzle_service.py`, `data/puzzle_words.py` |
| Project labs with AI review | `services/project_service.py`, `prompts/project_review.py` |
| Certificates: PDF, QR code, public verification | `services/certificate_service.py` |
| **Unity simulation:** user list, score syncing, AI-evaluated results | `api/v1/simulation.py` |
| Email login: Google, forgot and reset password | `api/v1/auth.py`, `services/email.py` |
| Roman Urdu mode for AI responses | `prompts/`, `language` field on AI requests |
| Per-user AI rate limiting | `core/ratelimit.py` |
| RAG agent tools (LlamaIndex + Qdrant) | `app/agent/` (see [note](#rag-agent-tools)) |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI, Uvicorn |
| Language | Python 3 |
| Database | PostgreSQL 16 (SQLite for fast local tests) |
| ORM and migrations | SQLAlchemy 2, Alembic, psycopg 3 |
| Validation | Pydantic v2, pydantic-settings |
| Auth | PyJWT, bcrypt, Google ID-token verification (`google-auth`) |
| AI | Google Gemini API, with retries and a fallback model |
| PDFs | ReportLab, Pillow |
| Email | SMTP (password reset) |
| Tests | pytest |

---

## Architecture

```
┌────────────────────┐
│  React web app     │ ──┐
├────────────────────┤   │        ┌────────────────────┐        ┌───────────────┐
│  Flutter mobile    │ ──┼─ REST ─►  FastAPI backend   │ ─────► │  Gemini API   │
├────────────────────┤   │        │  /api/v1           │        │ (AI + grading)│
│  Unity 3D factory  │ ──┘        ├────────────────────┤        └───────────────┘
└────────────────────┘            │  PostgreSQL        │
                                  │  users, progress,  │
                                  │  scores, sessions  │
                                  └────────────────────┘
```

The code is layered: **routes** (`api/v1`) call **services**, which use **models** and **prompts**. Routes stay thin, and all business rules live in services.

---

## Project Structure

```
WingLabsAI-Simulation-backend/
└─ backend/
   ├─ app/
   │  ├─ main.py            FastAPI app, CORS, error handlers, /health
   │  ├─ api/v1/            Routes: auth, profile, courses, progress, ai, quiz,
   │  │                     certificates, projects, simulation, time_travel, puzzle
   │  ├─ core/              config, security (JWT, hashing), deps, rate limiter
   │  ├─ db/                SQLAlchemy base and session
   │  ├─ models/            Database tables
   │  ├─ schemas/           Request and response models (Pydantic)
   │  ├─ services/          Business logic (AI, quiz, points, certificates, ...)
   │  ├─ prompts/           Gemini prompts
   │  ├─ data/              Puzzle words, time-travel scenarios
   │  ├─ utils/             Hashing and time helpers
   │  └─ agent/             RAG agent tools (LlamaIndex + Qdrant)
   ├─ alembic/              Migrations
   ├─ assets/certificates/  Fonts, signatures, signers.json
   ├─ scripts/              check_gemini.py, seed_courses.py
   ├─ tests/                Automated tests
   ├─ API.md                Endpoint guide for frontend developers
   ├─ docker-compose.yml    Local PostgreSQL
   ├─ requirements.txt
   └─ .env.example
```

---

## Getting Started

### Requirements
- **Python 3.11 or newer** (recommended)
- **PostgreSQL** (installed locally, or use the included Docker Compose file)
- A **Gemini API key** from Google AI Studio

### 1. Start PostgreSQL (optional, with Docker)

```bash
cd backend
docker compose up -d
```

This starts PostgreSQL 16 on port 5432 with a database named `winglabs` (user `postgres`, password `postgres`).

### 2. Install and run

**Windows (PowerShell)**
```powershell
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env        # then fill DATABASE_URL, SECRET_KEY, GEMINI_API_KEY
alembic upgrade head               # creates all tables
python -m scripts.check_gemini     # confirms the key works and lists usable models
python -m scripts.seed_courses --interval 12
uvicorn app.main:app --reload
```

**macOS / Linux**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # then fill DATABASE_URL, SECRET_KEY, GEMINI_API_KEY
alembic upgrade head
python -m scripts.check_gemini
python -m scripts.seed_courses --interval 12
uvicorn app.main:app --reload
```

Open **http://localhost:8000/docs**. Health check: `GET /health`.

After seeding, a demo account exists: `demo@winglabs.ai` / `Demo@12345`. Delete it before any public deployment.

---

## Configuration

Copy `.env.example` to `.env` and fill it in. **Never commit `.env`** (it is git-ignored).

| Variable | Meaning | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+psycopg://postgres:postgres@localhost:5432/winglabs` |
| `SECRET_KEY` | Long random string used to sign login tokens. **Change it.** | `change-me` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Login token lifetime | `1440` (24 h) |
| `CORS_ORIGINS` | Comma-separated frontend origins allowed to call the API | `http://localhost:5173,http://localhost:3000` |
| `DEFAULT_TIMEZONE` | Used for streaks and daily puzzle days | `Asia/Karachi` |
| `GEMINI_API_KEY` | Gemini key from Google AI Studio (needed for all AI features) | *(empty)* |
| `GEMINI_MODEL` | Main model | `gemini-flash-latest` |
| `GEMINI_FALLBACK_MODEL` | Used if the main model fails | `gemini-flash-lite-latest` |
| `GEMINI_TIMEOUT_SECONDS` | Per-call timeout | `60` |
| `GEMINI_MAX_RETRIES` | Retries on failure | `3` |
| `GEMINI_MIN_INTERVAL_SECONDS` | Minimum gap between Gemini calls (use about 12 for bulk work on a free key) | `0` |
| `AI_CALLS_PER_MINUTE` | Per-user limit on AI endpoints | `12` |
| `GOOGLE_CLIENT_ID` | Enables Google sign-in | *(empty)* |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM` | Email settings for password reset | *(empty)*, port `587` |
| `PASSWORD_RESET_TOKEN_EXPIRE_MINUTES` | Reset link lifetime | `30` |
| `PASSWORD_RESET_URL` | Frontend page that receives the reset token | `http://localhost:3000/reset-password` |
| `SIM_API_KEY` | Shared secret the Unity game sends in the `X-API-Key` header. Empty means the Unity key-protected endpoints refuse every call | *(empty)* |
| `POINTS_PER_PAGE` | Points for each new page read | `2` |
| `COURSE_COMPLETION_BONUS` | One-off bonus for finishing a course | `20` |
| `QUIZ_POINTS_PER_CORRECT` | Points per correct quiz answer | `1` |
| `PROJECT_POINTS_MAX` | Points for a 100/100 project review | `20` |
| `QUIZ_QUESTIONS_PER_TEST` | Questions per quiz | `5` |
| `QUESTION_BATCH_SIZE` | MCQs generated per Gemini call | `10` |
| `CERT_ISSUER_NAME` | Issuer name printed on certificates | `WingLabs AI LMS` |
| `CERT_VERIFY_URL` | Verification link inside the certificate QR code (`{code}` is replaced) | `http://localhost:8000/api/v1/certificates/verify/{code}` |

---

## Database and Migrations

Schema changes are managed with **Alembic**. Run `alembic upgrade head` after pulling new code.

| Table | Purpose |
|---|---|
| `users` | Accounts (email, password hash or Google login, timezone, points, streaks) |
| `courses`, `modules`, `pages` | Course content |
| `enrollments`, `page_reads` | Student progress |
| `points_ledger`, `activity_days` | Points history and streak calendar |
| `questions`, `user_seen_questions`, `quiz_attempts` | MCQ bank, no-repeat tracking, quiz results |
| `projects`, `project_submissions` | Project labs and AI reviews |
| `certificates` | Issued certificates |
| `puzzle_plays` | Daily puzzle games |
| `time_travel_sessions`, `time_travel_attempts` | Time-travel scenarios and graded attempts |
| `simulation_scores`, `simulation_results` | Scores and results from the Unity simulation |

---

## Seeding Demo Content

The seed script uses Gemini to generate courses, lesson notes and project labs, and creates the demo user.

```bash
python -m scripts.seed_courses --interval 12                 # 3 default aviation courses
python -m scripts.seed_courses --topics "Aerodynamics Basics" "Forces and Motion"
python -m scripts.seed_courses --modules 3 --pages 3 --interval 12   # free-tier friendly
python -m scripts.seed_courses --bank                        # also pre-generate MCQs
```

It is safe to run again: existing courses are kept and only empty pages are filled, so if Gemini hits a rate limit halfway you can simply re-run it.

Default courses: **Aerodynamics Basics**, **Forces and Motion**, **Airplane Components**.

---

## API Overview

Base URL: `http://localhost:8000/api/v1`. Send the login token as `Authorization: Bearer <access_token>`. Errors always look like `{"detail": "message"}`. A `503` means the AI service is down or rate limited; `429` means the per-user AI limit was hit (see the `Retry-After` header).

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `/auth/login`, `/auth/google`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/change-password` |
| Profile | `GET /profile`, `PATCH /profile` |
| Courses *(public)* | `GET /courses`, `GET /courses/{slug}`, `GET /courses/pages/{id}`, `POST /courses/{slug}/enroll` |
| Progress | `POST /progress/pages/{id}/read`, `GET /progress/summary`, `GET /progress/activity`, `GET /progress/leaderboard` *(public)* |
| Highlight helpers | `POST /ai/analogy`, `/ai/example`, `/ai/quiz-from-text`, `/ai/ask` |
| AI Study Lab | `POST /ai/lab`, `POST /ai/lab/stream` |
| Quiz | `POST /quiz/start`, `POST /quiz/{attempt_id}/submit`, `GET /quiz/history` |
| Projects | `GET /projects`, `POST /projects/{id}/submit`, `GET /projects/{id}/submissions`, `POST /projects/submissions/{id}/review` |
| Certificates | `GET /certificates`, `GET /certificates/eligibility/{slug}`, `POST /certificates/{slug}`, `GET /certificates/{code}/pdf`, `GET /certificates/verify/{code}` *(public)* |
| Daily Puzzle | `GET /puzzle/today`, `POST /puzzle/guess`, `GET /puzzle/stats` |
| Time to Travel | `GET /simulation/time-travel/topics`, `POST .../start`, `POST .../transcribe`, `POST .../sessions/{id}/attempts`, `GET .../attempts` |
| Unity simulation | `GET /simulation/users`, `POST /simulation/scores` (API key), `POST /simulation/results` (login token) |
| System | `GET /health` |

Full request and response details are in **[`backend/API.md`](backend/API.md)** and in the live docs at `/docs`.

---

## Unity Simulation Integration

The Unity aircraft factory uses the same database as the web and mobile apps, which is how scores sync across sites.

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /simulation/users` | `X-API-Key` header | List active registered users for Unity's name-based login |
| `POST /simulation/scores` | `X-API-Key` header | Store a score for a user id; returns `best_score` and `is_personal_best` |
| `POST /simulation/results` | `Authorization: Bearer <token>` | Save an AI-evaluated result (score and notes) for the signed-in user |

Setup:
1. Set `SIM_API_KEY` in the backend `.env` to a long random value.
2. Put the same value in the Unity project so it sends it as `X-API-Key`.
3. Scores are validated (finite, between 0 and 1,000,000,000), and if an email is sent it must match the user.

---

## How the Main Features Work

### AI Study Lab
`POST /ai/lab` takes a `mode`, a `course_slug`, optional `text`, recent `history` and a `language` (`english` or `roman_urdu`). Modes: `tutor`, `roadmap`, `map`, `flashcards`, `case`, `debate`, `teachback`, `reverse`, `weakness`, `notes`.

- Flashcards return as `cards`, the concept map as a `tree`, everything else as `result`.
- `POST /ai/lab/stream` streams text answers as they are written, one JSON line at a time (`{"t": "..."}`, then `{"done": true}`).
- The weakness detector uses the student's own past quiz mistakes.
- Long input is shortened rather than rejected, so a big paste never breaks the screen.

### MCQ quizzes
- Questions are generated in batches by Gemini and stored in a question bank.
- A per-user "seen" table means a student **never gets the same question twice**.
- Difficulty adapts to the student's level (Beginner, Learner, Intermediate, Advanced, Expert, unlocked at 0, 20, 60, 120 and 250 points) and recent accuracy.
- Correct answers are only sent back after the quiz is submitted.

### Time to Travel
- A student travels back to a historical aviation accident (9 scenarios across 3 syllabus topics, years 1940 to 1952) and must find the fault and prevent it.
- Scenarios are only revealed after `start`, and calling `start` again returns the same open case.
- Answers (20 to 4000 characters) can be typed or **spoken**: `POST .../transcribe` converts audio (wav, mp3, m4a, mp4, aac, ogg, flac, webm; up to 8 MB) to text first, so the student can correct it.
- **Gemini grades each attempt out of 100:** cause (0 to 40), solution (0 to 40) and reasoning (0 to 20).
- The accident counts as **prevented** only if the total is at least 60, cause and solution are each at least 20, and the answer does not rely on "just don't fly".
- 3 attempts per session. Feedback gives hints without revealing the real cause; the full cause and solutions are only shown once the session is finished.
- The grader is told to treat the student's answer as data, so attempts to talk it into a higher score are ignored.

### Daily Puzzle
One key aviation term per day. Students get 6 guesses, and each wrong guess unlocks a more obvious clue. Points for winning: 10, 8, 6, 4, 3 or 2 depending on the guess number. The answer is never sent to the client until the game is over.

### Points, streaks and certificates
- +2 points for each new page read, a +20 course completion bonus, points for quiz answers, projects and puzzle wins.
- Streaks are calculated in the student's own timezone.
- Finish every page of a course to claim a certificate: PDF with signatures and QR code, plus a public verification endpoint.

### RAG agent tools
`app/agent/` contains standalone tutor, debate, concept-mapper, flashcard, MCQ, learning-path, notes-review, teach-back and reverse-teacher tools built on **LlamaIndex** and a **Qdrant** knowledge base of the three aviation topics. These tools are not wired into the FastAPI routes yet and need extra packages (LlamaIndex, Qdrant client, Google GenAI integrations) plus `COLLECTION_NAME` and `EMBEDDING_MODEL` in `.env`. The live API serves these features through `services/lab_service.py` instead.

---

## Automated Tests

The tests are safe: they never touch your real database or the real Gemini API (Gemini calls are replaced with fakes).

```bash
cd backend
pytest                                   # fast run on a throw-away SQLite file
```

For a full run on PostgreSQL (includes the concurrency tests), create an **empty** database whose name contains `test`, then:

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:YOURPASSWORD@localhost:5432/winglabs_test"
pytest
```
```bash
TEST_DATABASE_URL="postgresql+psycopg://postgres:YOURPASSWORD@localhost:5432/winglabs_test" pytest
```

The tests **wipe every table** in the database they use, which is why its name must contain `test`. Without `TEST_DATABASE_URL`, SQLite is used and the 4 concurrency tests are skipped.

Coverage includes auth, profile, courses and notes, quizzes, points and streaks, certificates, projects, Study Lab, Time to Travel, Daily Puzzle, Unity simulation endpoints, security and concurrency.

---

## Certificate Customisation

- **Signers:** edit `backend/assets/certificates/signers.json` (name, role, signature image file).
- **Signature images:** `backend/assets/certificates/signatures/`.
- **Background design:** export your Canva design as a PNG (A4 landscape) to `backend/assets/certificates/template.png`. Leave the middle of the page empty for the name and course.
- Names are printed with built-in Latin fonts; characters outside Latin are replaced with `?`.

---

## Security and Reliability

- Passwords are hashed with **bcrypt**; login uses signed **JWT** tokens with an expiry.
- Google sign-in verifies the Google ID token on the server.
- Unity key-protected endpoints compare the API key in constant time and refuse all calls when `SIM_API_KEY` is not set.
- AI endpoints are rate limited **per user** (default 12 per minute) to protect the Gemini quota.
- Gemini failures (quota, network, bad output) become a clean `503` with a friendly message instead of a crash.
- Validation errors always return JSON, and non-finite numbers are handled safely.
- Quiz answers, puzzle words and time-travel solutions stay on the server until the student is allowed to see them.
- `.env` and database files are git-ignored; only `.env.example` is committed.

---

## Deployment Notes

- Set a strong `SECRET_KEY`, real `DATABASE_URL`, `SIM_API_KEY` and `CORS_ORIGINS` (add every frontend address).
- Run migrations on deploy: `alembic upgrade head`.
- Start with `uvicorn app.main:app --host 0.0.0.0 --port 8000` behind a reverse proxy with HTTPS.
- The AI rate limiter is **in-memory**, so it is accurate for a single server process. Use Redis if you run several workers.
- Set `CERT_VERIFY_URL` and `PASSWORD_RESET_URL` to your public addresses.
- Remove the demo user (`demo@winglabs.ai`) in production.

---

## Team

| Name | Role |
|---|---|
| Muhammad Asher Sajid Sheikh | Team lead, AI features |
| Maira Asghar | Backend (FastAPI + PostgreSQL) |
| Daniyal Akhtar | Web frontend, Mobile app |

---

<p align="center">Made with ☕ for the hackathon · <b>WingLabs AI</b></p>
