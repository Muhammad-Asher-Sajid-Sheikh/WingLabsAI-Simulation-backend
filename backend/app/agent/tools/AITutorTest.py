import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AITutor import (
    ask_personal_tutor,
    get_tutor_session_history,
)


def run_tutor_test() -> None:
    # Ensure index is loaded
    get_index(recreate_collection=False)

    session_id = "student_101_course_shipping"

    # Turn 1: Initial concept question
    print("--- Turn 1 ---")
    res1 = ask_personal_tutor(
        session_id=session_id,
        user_message="Can you explain how express shipping works in this course material?",
        course_topic="shipping_guide",
    )
    print("Tutor:", res1["answer"])
    print("Sources:", res1["sources"])

    # Turn 2: Follow-up relying on session history ("that", "heavier than the limit")
    print("\n--- Turn 2 (Follow-up using session history) ---")
    res2 = ask_personal_tutor(
        session_id=session_id,
        user_message="What happens if my package is 30 lbs? Can I still use that option?",
        course_topic="shipping_guide",
    )
    print("Tutor:", res2["answer"])

    # Inspect stored human, tool, and assistant messages
    print("\n--- Stored Session History ---")
    for idx, msg in enumerate(get_tutor_session_history(session_id), start=1):
        preview = msg["content"].replace("\n", " ")[:110]
        print(f"{idx}. [{msg['role'].upper()}] {preview}...")


if __name__ == "__main__":
    run_tutor_test()