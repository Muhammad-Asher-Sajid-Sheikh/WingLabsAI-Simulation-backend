import sys
from pathlib import Path

# Resolves to C:\Users\asher\Desktop\Projects\WingLabsAI-Simulation-backend
ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import DATA_DIR, get_index
from backend.app.agent.tools.rag_tool import query_rag, retrieve_context

SAMPLE_FILES = {
    "returns_policy.txt": """Returns and Refunds Policy

Standard Return Window:
Customers may return unused items in their original packaging within 30 calendar days of delivery for a full refund to the original payment method.

Non-Returnable Items:
Gift cards, downloadable software licenses, and custom-engraved items cannot be returned unless they arrive damaged or defective.

Return Shipping:
Free return labels are provided for defective items or incorrect shipments. For standard returns, a flat $6.50 return shipping fee is deducted from the refund.

Refund Processing Time:
Once the warehouse receives and inspects the returned item, refunds are issued within 3 to 5 business days.
""",
    "shipping_guide.txt": """Shipping and Delivery Guide

Standard Shipping:
Orders placed before 2:00 PM local time on business days ship the same day. Standard ground delivery takes 3 to 5 business days.

Express Shipping:
Two-day express shipping is available on orders under 25 lbs. Cutoff time is 12:00 PM on business days; weekend deliveries are not available.

Order Tracking:
A tracking link is sent by email once the carrier scans the parcel. Tracking status may take up to 12 hours after label creation to update.

Delayed or Lost Packages:
If a package has no tracking movement for 7 consecutive days past the estimated delivery date, contact support with the order ID for a replacement or reshipment.
""",
}


def seed_sample_data() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for filename, content in SAMPLE_FILES.items():
        target = DATA_DIR / filename
        target.write_text(content.strip() + "\n", encoding="utf-8")
    print(f"Wrote {len(SAMPLE_FILES)} sample files to {DATA_DIR}")


def run_tests() -> None:
    seed_sample_data()

    # Build/rebuild local Qdrant collection from the .txt files
    print("\n--- Indexing documents into Qdrant ---")
    get_index(recreate_collection=True)

    # 1. Test raw retriever with topic filter
    print("\n--- Testing retrieve_context (topic='returns_policy') ---")
    hits = retrieve_context(
        query="How much does return shipping cost and can I return a gift card?",
        topic="returns_policy",
        top_k=3,
    )
    for i, hit in enumerate(hits, start=1):
        print(
            f"[{i}] score={hit['score']:.4f} | topic={hit['topic']} | "
            f"file={hit['source_file']}\n{hit['content'].strip()}\n"
        )

    # 2. Test grounded answer generation with gemini-3.6-flash
    print("--- Testing query_rag (topic='shipping_guide') ---")
    shipping_answer = query_rag(
        question="What is the express shipping cutoff and weight limit?",
        topic="shipping_guide",
        top_k=3,
    )
    print("Answer:", shipping_answer)

    # 3. Test out-of-context / missing-info handling
    print("\n--- Testing query_rag with info not in docs ---")
    missing_answer = query_rag(
        question="What is the warranty period on laptops?",
        top_k=3,
    )
    print("Answer:", missing_answer)


if __name__ == "__main__":
    run_tests()