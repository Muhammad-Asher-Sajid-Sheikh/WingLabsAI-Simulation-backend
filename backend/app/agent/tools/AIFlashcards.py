from typing import Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

MAX_FLASHCARDS = 20


class FlashcardItem(BaseModel):
    card_number: int = Field(..., ge=1, le=MAX_FLASHCARDS)
    revision_point: str = Field(
        ...,
        description="Concise 1-2 line revision key point, ideally within 10-15 words.",
    )


class FlashcardSet(BaseModel):
    cards: list[FlashcardItem]


FLASHCARD_SYSTEM_PROMPT = (
    "You are an AI Flashcard Generator for quick end-of-topic revision. "
    "Generate concise revision flashcards grounded strictly in the retrieved course/topic notes.\n\n"
    "Rules:\n"
    "1. Each flashcard must be a 1-2 line revision key point, ideally within 10-15 words.\n"
    "2. Cover the most important facts, rules, definitions, or steps in the retrieved context.\n"
    "3. Do not invent facts outside the retrieved context.\n"
    "4. Number cards sequentially starting at 1 up to the requested count (maximum 20)."
)


def _format_topic_context(chunks: list[dict]) -> str:
    if not chunks:
        return "No matching notes found in the vector database for this topic."
    return "\n\n---\n\n".join(
        f"[Source: {c.get('source_file', 'unknown')}]\n{c['content'].strip()}"
        for c in chunks
    )


def generate_flashcards(
    topic: str,
    num_cards: int = 10,
    top_k: int = 8,
) -> dict[str, str]:
    """
    Generates revision flashcards for a given topic/course name from Qdrant.

    Returns:
        {"1": "10-15 word revision point...", "2": "10-15 word revision point...", ...}
    """
    configure_llama_index()

    clamped_count = max(1, min(num_cards, MAX_FLASHCARDS))

    chunks = retrieve_context(
        query=f"key concepts rules summary revision points for {topic}",
        topic=topic,
        top_k=top_k,
    )
    context_str = _format_topic_context(chunks)

    user_prompt = (
        f"Topic / Course Name: {topic}\n"
        f"Number of Flashcards to Generate: {clamped_count}\n\n"
        f"Retrieved Notes:\n====================\n{context_str}\n====================\n\n"
        f"Generate {clamped_count} concise revision flashcards (ideally 10-15 words each)."
    )

    structured_llm = Settings.llm.as_structured_llm(FlashcardSet)
    response = structured_llm.chat(
        [
            ChatMessage(role=MessageRole.SYSTEM, content=FLASHCARD_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=user_prompt),
        ]
    )

    flashcard_set: FlashcardSet = response.raw
    result: dict[str, str] = {}

    for idx, item in enumerate(flashcard_set.cards[:clamped_count], start=1):
        words = item.revision_point.strip().split()
        # Softly trim if a single card runs well past ~20 words while preserving readability
        if len(words) > 22:
            point = " ".join(words[:22]).rstrip(",;:") + "..."
        else:
            point = " ".join(words)
        result[str(idx)] = point

    return result