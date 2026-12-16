import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import get_index
from backend.app.agent.tools.AIConceptMapper import generate_concept_map


def run_test() -> None:
    get_index(recreate_collection=False)

    lengthy_notes = """
    Our e-commerce logistics workflow splits into two main delivery tiers: Standard Shipping
    and Express Shipping. For Standard Shipping, orders placed before 2:00 PM local time on
    business days are dispatched the same day, and ground transit takes 3 to 5 business days.
    Express Shipping offers 2-day delivery, but only for parcels under 25 lbs, requires ordering
    before 12:00 PM on business days, and does not deliver on weekends. Once any parcel is
    scanned by the carrier, customers receive an automated tracking link by email, though status
    updates can lag up to 12 hours after label creation. Finally, if a shipment shows zero tracking
    movement for 7 consecutive days past its estimated delivery date, support triggers a replacement
    or reshipment using the customer's order ID.
    """

    result = generate_concept_map(
        notes=lengthy_notes,
        topic="shipping_guide",
    )

    if not result.get("success"):
        print("Error:", result)
        return

    print("--- Central Topic ---")
    print(result["central_topic"])

    print("\n--- Mermaid Mind Map ---")
    print(result["mermaid"])

    print("\n--- Graph Nodes & Edges ---")
    print(json.dumps(result["graph"], indent=2))


if __name__ == "__main__":
    run_test()