import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AIFlashcards import generate_flashcards


def run_test() -> None:
    get_index(recreate_collection=False)

    cards = generate_flashcards(
        topic="returns_policy",
        num_cards=6,
    )
    print(json.dumps(cards, indent=2))


if __name__ == "__main__":
    run_test()