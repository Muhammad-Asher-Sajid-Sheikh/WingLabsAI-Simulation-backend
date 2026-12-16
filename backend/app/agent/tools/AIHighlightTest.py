import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.tools.AIHighlight import run_highlight_ai


def run_test() -> None:
    paragraph = (
        "Two-day express shipping is available on orders under 25 lbs. "
        "The cutoff time is 12:00 PM on business days, and weekend deliveries are not available."
    )

    print("--- Option: analogy ---")
    print(json.dumps(run_highlight_ai(paragraph=paragraph, option="analogy"), indent=2))

    print("\n--- Option: example ---")
    print(json.dumps(run_highlight_ai(paragraph=paragraph, option="example"), indent=2))

    print("\n--- Option: quiz ---")
    print(json.dumps(run_highlight_ai(paragraph=paragraph, option="quiz"), indent=2))


if __name__ == "__main__":
    run_test()