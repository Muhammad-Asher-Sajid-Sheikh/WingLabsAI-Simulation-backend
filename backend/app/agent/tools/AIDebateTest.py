import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AIDebate import debate_turn, get_debate_history


def run_debate_test() -> None:
    get_index(recreate_collection=False)

    session_id = "debate_student_42_shipping"
    topic = "shipping_guide"

    # Round 1
    print("--- Round 1 ---")
    r1 = debate_turn(
        session_id=session_id,
        topic=topic,
        student_argument=(
            "Express shipping is always the best choice because any customer can order "
            "late on a Friday afternoon and get their package delivered on Sunday."
        ),
    )
    print("AI Rebuttal:\n", r1["rebuttal"])

    # Round 2 (Student tries to defend / pivot)
    print("\n--- Round 2 ---")
    r2 = debate_turn(
        session_id=session_id,
        topic=topic,
        student_argument=(
            "Okay, fair point on weekends, but as long as they order before 12:00 PM on a "
            "weekday, any order regardless of size qualifies for two-day express shipping."
        ),
    )
    print("AI Rebuttal:\n", r2["rebuttal"])

    print(f"\nTotal debate rounds logged: {r2['turn_count']}")


if __name__ == "__main__":
    run_debate_test()