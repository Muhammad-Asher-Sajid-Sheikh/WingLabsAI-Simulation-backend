import sys
from pathlib import Path

# Resolves to C:\Users\asher\Desktop\Projects\WingLabsAI-Simulation-backend
ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.agent.db.rag_store import DATA_DIR, get_index, load_txt_documents
from backend.app.agent.tools.rag_tool import retrieve_context


def run_tests() -> None:
    files = sorted(DATA_DIR.rglob("*.txt"))
    if not files:
        raise RuntimeError(f"No .txt documents found in {DATA_DIR}")

    documents = load_txt_documents()
    if not documents:
        raise RuntimeError(f"No readable .txt documents found in {DATA_DIR}")
    print(f"Found {len(files)} text files in {DATA_DIR}:")
    for path in files:
        print(f"- {path.relative_to(DATA_DIR)}")

    print("\n--- Indexing documents into Qdrant ---")
    get_index(recreate_collection=True)

    queries = {
        "aerodynamics_basics": "How does angle of attack affect lift and what causes a stall?",
        "forces_and_motion": "How do the four forces of flight affect airplane motion and how do pitch roll and yaw differ?",
        "airplane_components": "What do the ailerons, elevator, rudder, flaps, and landing gear do?",
    }
    for topic, question in queries.items():
        print(f"\n--- Testing retrieval (topic='{topic}') ---")
        hits = retrieve_context(query=question, topic=topic, top_k=2)
        if not hits:
            raise RuntimeError(f"No documents retrieved for topic '{topic}'")
        for i, hit in enumerate(hits, start=1):
            print(
                f"[{i}] score={hit['score']:.4f} | topic={hit['topic']} | "
                f"file={hit['source_file']}\n{hit['content'].strip()}\n"
            )


if __name__ == "__main__":
    run_tests()