import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AILearningPathGenerator import generate_learning_path


def run_test() -> None:
    get_index(recreate_collection=False)

    roadmap = generate_learning_path(
        course_name="E-Commerce Logistics & Fulfillment Mastery",
        course_topic="shipping_guide",
        current_level="Beginner",
        target_weeks=8,
        weekly_hours=5,
        learning_goal="Master shipping workflows, cutoffs, tracking, and lost-package resolution",
    )

    print(json.dumps(roadmap, indent=2))


if __name__ == "__main__":
    run_test()