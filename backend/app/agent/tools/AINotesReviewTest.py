import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AINotesReview import review_student_notes


def run_test() -> None:
    get_index(recreate_collection=False)

    # Test 1: Checked against returns_policy in Qdrant + grammar errors
    sample_policy_notes = """
    Customer can returns any item within 60 days for full refund, even gift cards.
    Standard return shipping are completely free for all customer.
    Refunds takes 10 business days after warehouse inspect the item.
    """

    print("--- Review Against Qdrant (topic='returns_policy') ---")
    review_1 = review_student_notes(
        notes=sample_policy_notes,
        topic="returns_policy",
    )
    print(json.dumps(review_1, indent=2))

    # Test 2: Math/Physics formula + grammar check
    sample_formula_notes = """
    Langrage multiplier method is used for find unconstrained maxima.
    The Langrage formula is L(x, y, lambda) = f(x, y) * lambda * g(x, y).
    """

    print("\n--- Formula & Grammar Review ---")
    review_2 = review_student_notes(notes=sample_formula_notes)
    print(json.dumps(review_2, indent=2))


if __name__ == "__main__":
    run_test()