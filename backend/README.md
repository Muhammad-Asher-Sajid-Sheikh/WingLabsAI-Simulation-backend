# WingLabs AI LMS: Backend (FastAPI + PostgreSQL + Gemini)

## Run it (Windows PowerShell)
```powershell
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env          # then fill DATABASE_URL, SECRET_KEY, GEMINI_API_KEY
alembic upgrade head                 # creates the tables (migration is already in the repo)
python -m scripts.check_gemini       # confirms the key works and shows usable models
python -m scripts.seed_courses --interval 12   # generates courses + notes + projects + demo user
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs. Demo login after seeding: `demo@winglabs.ai` / `Demo@12345`.
Frontend developers: see **API.md**.

## Automated tests (safe: never touches your real database or the real Gemini)
```powershell
pytest                                # fast run on a throw-away SQLite file
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:YOURPASSWORD@localhost:5432/winglabs_test"
pytest                                # full run on PostgreSQL (needs an EMPTY database named ...test...)
```
Create `winglabs_test` in pgAdmin first. The tests wipe every table in the database they use, which is why the
name must contain "test". Without `TEST_DATABASE_URL` they use SQLite and the 4 concurrency tests are skipped.

## What was built
| Feature | Where |
|---|---|
| AI notes (W3Schools-style lessons) | `services/notes_service.py`, `scripts/seed_courses.py` |
| Non-repeating AI MCQs | `services/quiz_service.py` (question bank + per-user "seen" table) |
| Highlight buttons: analogy / another example / quiz / ask tutor | `services/highlight_service.py`, `api/v1/ai.py` |
| Streak system | `services/streak_service.py` |
| Points (+2 per new page, quiz, project, course bonus) | `services/points_service.py`, `progress_service.py` |
| Certificate PDF + public verification + QR | `services/certificate_service.py` |
| Adaptive difficulty | `services/difficulty_service.py` |
| Project labs with AI review | `services/project_service.py` |
| Extras | leaderboard, activity calendar, Roman Urdu mode, rate limiting |

## Certificate customisation
- Signer names and signature images: edit `assets/certificates/signers.json`.
- Canva design: export it as PNG (A4 landscape) to `assets/certificates/template.png`; it becomes the background
  (leave the middle of the page empty for the name and course).
- Signature images: `assets/certificates/signatures/signer1.png`, `signer2.png`, `signer3.png`.
- Names are printed with built-in Latin fonts; characters outside Latin are replaced with `?`.

## Notes
- No new database migration is needed beyond `1f2c5392eb12_initial_schema.py`.
- Free Gemini keys have low requests-per-minute: seed with `--interval 12`; the app caps each user at
  `AI_CALLS_PER_MINUTE` calls to `/ai/*`.
