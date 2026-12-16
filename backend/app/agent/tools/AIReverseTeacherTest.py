import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AIReverseTeacher import (
    get_reverse_teacher_history,
    reverse_teacher_turn,
)


def run_test() -> None:
    get_index(recreate_collection=False)

    session_id = "rev_teacher_session_1"
    topic = "returns_policy"

    # Turn 1: Human teaches the initial concept
    print("--- Turn 1 (Teacher explains) ---")
    t1 = reverse_teacher_turn(
        session_id=session_id,
        topic=topic,
        teacher_message=(
            "Let's start with returns. Customers have 30 calendar days after delivery to "
            "return unused items in original packaging for a full refund."
        ),
    )
    print("Result:", t1)

    # Turn 2: Human continues teaching exceptions/fees
    print("\n--- Turn 2 (Teacher explains exceptions & shipping fee) ---")
    t2 = reverse_teacher_turn(
        session_id=session_id,
        topic=topic,
        teacher_message=(
            "Standard returns deduct a $6.50 return shipping fee from the refund, while "
            "defective items get free return labels. Gift cards are non-returnable unless defective."
        ),
    )
    print("Result:", t2)

    # Inspect stored human, tool, and assistant messages
    print("\n--- Stored Session History ---")
    for idx, msg in enumerate(get_reverse_teacher_history(session_id), start=1):
        preview = msg["content"].replace("\n", " ")[:100]
        print(f"{idx}. [{msg['role'].upper()}] {preview}...")


if __name__ == "__main__":
    run_test()