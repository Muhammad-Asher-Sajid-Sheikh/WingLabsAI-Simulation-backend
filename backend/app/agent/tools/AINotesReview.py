from typing import Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context


class NoteWeaknessItem(BaseModel):
    title: str = Field(
        ...,
        description="Short, specific heading for the weakness or mistake (e.g., 'Lagrange Formula Incorrect', 'Grammar Mistake in Shipping Rule').",
    )
    description: str = Field(
        ...,
        description="Clear explanation of the conceptual/grammar weakness found in the notes along with the exact correction and improvement suggestion.",
    )


class NotesReviewReport(BaseModel):
    weaknesses: list[NoteWeaknessItem]


NOTES_REVIEW_SYSTEM_PROMPT = (
    "You are an AI Study Notes Reviewer ('Ask Your Notes'). "
    "Analyze the student's provided notes to identify weaknesses and give actionable suggestions.\n\n"
    "Check for TWO categories of issues:\n"
    "1. Conceptual, factual, or formula mistakes — cross-check the student's notes carefully "
    "against the Retrieved Course Reference Material from the vector database (and standard domain rules).\n"
    "2. Grammar, spelling, and clarity mistakes — catch grammatical errors, unclear phrasing, or misused terms.\n\n"
    "Rules:\n"
    "- For every weakness found, create an item with a concise, descriptive 'title' and a helpful 'description' "
    "that explains what is wrong and provides the exact correction/suggestion.\n"
    "- Do not invent mistakes if a statement is already accurate.\n"
    "- If the notes have no conceptual or grammar issues at all, return a single item titled "
    "'No Major Weaknesses Found' with a brief summary confirming accuracy and offering one optional study tip."
)


def _format_reference_context(chunks: list[dict]) -> str:
    if not chunks:
        return "No matching reference notes were found in the vector database."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def review_student_notes(
    notes: str,
    topic: Optional[str] = None,
    top_k: int = 6,
) -> dict[str, str]:
    """
    Reviews student-provided notes for conceptual/formula mistakes (checked against Qdrant)
    and grammar mistakes, returning a flat dictionary:
    {
        "Weakness Title 1": "Explanation + correction/suggestion...",
        "Weakness Title 2": "Explanation + correction/suggestion..."
    }
    """
    configure_llama_index()

    cleaned_notes = notes.strip()
    if not cleaned_notes:
        return {"Empty Notes": "Please provide your study notes so I can review them."}

    # Query Qdrant using the student's notes to retrieve relevant ground-truth material
    chunks = retrieve_context(
        query=cleaned_notes[:1000],
        topic=topic,
        top_k=top_k,
    )
    reference_context = _format_reference_context(chunks)

    user_prompt = (
        f"Retrieved Course Reference Material (from Vector DB):\n"
        f"====================\n"
        f"{reference_context}\n"
        f"====================\n\n"
        f"Student's Notes to Review:\n"
        f"====================\n"
        f"{cleaned_notes}\n"
        f"====================\n\n"
        f"Identify all conceptual/formula weaknesses (compared against the reference material) "
        f"and grammar mistakes, and provide clear suggestions for each."
    )

    structured_llm = Settings.llm.as_structured_llm(NotesReviewReport)
    response = structured_llm.chat(
        [
            ChatMessage(role=MessageRole.SYSTEM, content=NOTES_REVIEW_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=user_prompt),
        ]
    )

    report: NotesReviewReport = response.raw
    result: dict[str, str] = {}

    for item in report.weaknesses:
        key = item.title.strip()
        # Avoid overwriting if the model emits duplicate titles
        if key in result:
            suffix = 2
            while f"{key} ({suffix})" in result:
                suffix += 1
            key = f"{key} ({suffix})"
        result[key] = item.description.strip()

    return result