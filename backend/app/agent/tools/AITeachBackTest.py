import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AITeachBack import evaluate_teach_back


def run_test() -> None:
    get_index(recreate_collection=False)

    # Student explains returns_policy in their own words (mostly right, one wrong fee, one missing rule)
    student_attempt = (
        "So basically, if a customer buys something and hasn't used it, they have 30 days "
        "from when it arrives to send it back in the original box for a refund. "
        "If the item arrived broken, return shipping is free, otherwise they pay $10 for the label. "
        "Once it gets back to the warehouse, they get their money back in 3 to 5 business days."
    )

    result = evaluate_teach_back(
        topic="returns_policy",
        student_explanation=student_attempt,
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    run_test()