"""Seed script: generates courses + lesson notes with Gemini, project labs, an optional MCQ bank,
and a demo user.  Safe to run again: existing courses are kept and only EMPTY pages are filled,
so if Gemini hits a rate limit halfway you simply re-run it.

Run from the backend/ folder (venv active):

    python -m scripts.seed_courses                       # 3 default aviation courses
    python -m scripts.seed_courses --topics "Aerodynamics Basics" "Forces and Motion"
    python -m scripts.seed_courses --modules 3 --pages 3 --interval 12   # free-tier friendly
    python -m scripts.seed_courses --bank                # also pre-generate MCQs (faster first quiz)
"""
import argparse

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.course import Course
from app.models.project import Project
from app.models.user import User
from app.services import notes_service, project_service, quiz_service
from app.services.ai_service import AIServiceError

DEFAULT_TOPICS = ["Aerodynamics Basics", "Forces and Motion", "Airplane Components"]
DEMO_EMAIL = "demo@winglabs.ai"
DEMO_PASSWORD = "Demo@12345"


def ensure_demo_user(db) -> None:
    if db.scalar(select(User).where(User.email == DEMO_EMAIL)) is None:
        db.add(User(email=DEMO_EMAIL, full_name="Demo Student", hashed_password=hash_password(DEMO_PASSWORD), timezone=settings.DEFAULT_TIMEZONE))
        db.commit()
        print(f"Created demo user  {DEMO_EMAIL} / {DEMO_PASSWORD}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate demo content with Gemini")
    ap.add_argument("--topics", nargs="+", default=DEFAULT_TOPICS, help="course topics to generate")
    ap.add_argument("--level", default="beginner")
    ap.add_argument("--modules", type=int, default=3)
    ap.add_argument("--pages", type=int, default=3, help="pages per module")
    ap.add_argument("--interval", type=float, default=None, help="seconds between Gemini calls (use ~12 on the free tier)")
    ap.add_argument("--no-projects", action="store_true", help="skip project-lab generation")
    ap.add_argument("--bank", action="store_true", help="pre-generate MCQs for difficulty levels 1-3")
    args = ap.parse_args()

    if not settings.GEMINI_API_KEY:
        raise SystemExit("GEMINI_API_KEY is empty. Put it in backend/.env first.")
    if args.interval is not None:
        settings.GEMINI_MIN_INTERVAL_SECONDS = args.interval

    db = SessionLocal()
    try:
        ensure_demo_user(db)
        for topic in args.topics:
            print(f"\n=== {topic} ===")
            try:
                course, stats = notes_service.generate_course(db, topic, args.level, args.modules, args.pages, progress=print)
            except AIServiceError as exc:
                print(f"! Could not generate '{topic}': {exc}\n  Run the script again later; it continues where it stopped.")
                continue
            print(f"  pages generated: {stats['generated']}, failed: {stats['failed']}, were empty: {stats['total_missing']}")

            if stats["failed"]:
                continue  # finish the notes first (re-run), then projects/questions

            if not args.no_projects and db.scalar(select(Project.id).where(Project.course_id == course.id)) is None:
                try:
                    p = project_service.generate_project(db, course)
                    print(f"  project lab created: {p.title}")
                except AIServiceError as exc:
                    print(f"  ! project generation failed: {exc}")

            if args.bank:
                for difficulty in (1, 2, 3):
                    try:
                        n = quiz_service.fill_bank(db, course, difficulty)
                        print(f"  MCQ bank: +{n} questions at difficulty {difficulty}")
                    except AIServiceError as exc:
                        print(f"  ! MCQ bank failed at difficulty {difficulty}: {exc}")

        total = db.scalar(select(Course.id).limit(1))
        print("\nDone." if total else "\nDone (no courses created).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
