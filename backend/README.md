# WingLabs AI LMS: Backend (FastAPI + PostgreSQL)

## Setup (Windows / Git Bash)
```bash
cd backend
python -m venv venv
source venv/Scripts/activate        # Git Bash. (PowerShell: venv\Scripts\Activate.ps1)
pip install -r requirements.txt
cp .env.example .env                # then edit values
docker compose up -d                # starts PostgreSQL on :5432
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

## Tests
```bash
pytest
```

## Layout
- `app/api/v1/`   routers (auth, profile, courses, progress, ai, quiz, certificates, projects)
- `app/models/`   SQLAlchemy models
- `app/schemas/`  Pydantic request/response models
- `app/services/` business logic (AI, points, streak, quiz bank, certificates)
- `app/prompts/`  LLM prompt templates
- `alembic/`      DB migrations (commit these!)
- `scripts/`      seed scripts
