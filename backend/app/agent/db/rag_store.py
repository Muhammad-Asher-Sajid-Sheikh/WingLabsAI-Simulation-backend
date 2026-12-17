from pathlib import Path
from typing import Optional
import os
from dotenv import load_dotenv

from llama_index.core import (
    Document,
    Settings,
    SimpleDirectoryReader,
    StorageContext,
    VectorStoreIndex,
)
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.vector_stores import (
    FilterCondition,
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)
from llama_index.embeddings.google_genai import GoogleGenAIEmbedding
from llama_index.llms.google_genai import GoogleGenAI
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

load_dotenv(dotenv_path=Path(__file__).resolve().parents[3] / ".env")


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
QDRANT_DIR = BASE_DIR / "qdrant_data"
COLLECTION_NAME = str(os.environ["COLLECTION_NAME"])
LLM_MODEL = str(os.environ["GEMINI_MODEL"])
EMBEDDING_MODEL = str(os.environ["EMBEDDING_MODEL"])

GEMINI_API_KEY = str(os.environ["GEMINI_API_KEY"])


def configure_llama_index() -> None:
    # Leave temperature/top_p/top_k unset for gemini-3.6-flash
    Settings.llm = GoogleGenAI(model=LLM_MODEL, api_key=GEMINI_API_KEY)
    Settings.embed_model = GoogleGenAIEmbedding(
        model_name=EMBEDDING_MODEL,
        api_key=GEMINI_API_KEY,
    )
    Settings.node_parser = SentenceSplitter(chunk_size=512, chunk_overlap=64)


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    QDRANT_DIR.mkdir(parents=True, exist_ok=True)


_LOCAL_CLIENT: Optional[QdrantClient] = None


def get_qdrant_client(in_memory: bool = False) -> QdrantClient:
    global _LOCAL_CLIENT
    ensure_directories()
    if in_memory:
        return QdrantClient(":memory:")
    if _LOCAL_CLIENT is None:
        _LOCAL_CLIENT = QdrantClient(path=str(QDRANT_DIR))
    return _LOCAL_CLIENT


def load_txt_documents(data_dir: Path = DATA_DIR) -> list[Document]:
    ensure_directories()
    txt_files = sorted(data_dir.rglob("*.txt"))
    if not txt_files:
        return []

    def extract_metadata(file_path: str) -> dict:
        path = Path(file_path)
        rel_parts = path.relative_to(data_dir).parts
        # Uses subfolder name if nested (data/<topic>/file.txt), else filename stem
        topic = rel_parts[0] if len(rel_parts) > 1 else path.stem
        return {
            "topic": topic,
            "source_file": path.name,
            "relative_path": str(path.relative_to(data_dir)),
        }

    reader = SimpleDirectoryReader(
        input_dir=str(data_dir),
        required_exts=[".txt"],
        recursive=True,
        file_metadata=extract_metadata,
    )
    return reader.load_data()


def get_index(
    in_memory: bool = False,
    recreate_collection: bool = False,
) -> VectorStoreIndex:
    configure_llama_index()
    client = get_qdrant_client(in_memory=in_memory)

    if recreate_collection and client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    collection_exists = client.collection_exists(COLLECTION_NAME)

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
    )
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    if collection_exists:
        return VectorStoreIndex.from_vector_store(
            vector_store=vector_store,
            storage_context=storage_context,
        )

    documents = load_txt_documents()
    return VectorStoreIndex.from_documents(
        documents=documents,
        storage_context=storage_context,
        show_progress=True,
    )


def get_retriever(
    topic: Optional[str] = None,
    similarity_top_k: int = 4,
    in_memory: bool = False,
):
    index = get_index(in_memory=in_memory)

    filters = None
    if topic:
        filters = MetadataFilters(
            filters=[
                MetadataFilter(
                    key="topic",
                    value=topic,
                    operator=FilterOperator.EQ,
                )
            ],
            condition=FilterCondition.AND,
        )

    return index.as_retriever(
        similarity_top_k=similarity_top_k,
        filters=filters,
    )