from typing import Optional

from llama_index.core import PromptTemplate

from backend.app.agent.db.rag_store import get_index, get_retriever

from llama_index.core.vector_stores import (
    FilterCondition,
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)

STRICT_QA_PROMPT = PromptTemplate(
    "Context information is below.\n"
    "---------------------\n"
    "{context_str}\n"
    "---------------------\n"
    "Given the context information and not prior knowledge, "
    "answer the query. If the context does not contain the answer, state that clearly.\n"
    "Query: {query_str}\n"
    "Answer: "
)


def retrieve_context(
    query: str,
    topic: Optional[str] = None,
    top_k: int = 4,
    in_memory: bool = False,
) -> list[dict]:
    retriever = get_retriever(
        topic=topic,
        similarity_top_k=top_k,
        in_memory=in_memory,
    )
    nodes = retriever.retrieve(query)
    return [
        {
            "content": node.get_content(),
            "score": node.score,
            "topic": node.metadata.get("topic"),
            "source_file": node.metadata.get("source_file"),
        }
        for node in nodes
    ]


def query_rag(
    question: str,
    topic: Optional[str] = None,
    top_k: int = 4,
    in_memory: bool = False,
) -> str:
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

    query_engine = index.as_query_engine(
        similarity_top_k=top_k,
        filters=filters,
        text_qa_template=STRICT_QA_PROMPT,
    )
    response = query_engine.query(question)
    return str(response)