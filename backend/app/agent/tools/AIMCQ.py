from typing import Literal

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

BUSY_ERROR_RESPONSE = {
    "success": False,
    "error": "503 not available or busy",
}

OptionLetter = Literal["A", "B", "C", "D"]


class MCQItem(BaseModel):
    num: int = Field(..., ge=1, description="Sequential question number starting at 1.")
    question: str = Field(..., description="Clear multiple-choice question grounded in the topic.")
    options: list[str] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Four answer choices corresponding to A, B, C, and D.",
    )
    answer: OptionLetter = Field(
        ...,
        description="Correct option letter: 'A', 'B', 'C', or 'D'.",
    )


class MCQListResponse(BaseModel):
    mcqs: list[MCQItem]


MCQ_SYSTEM_PROMPT = (
    "You are an AI MCQ Generator for a learning platform. "
    "Generate accurate multiple-choice questions grounded in the Retrieved Topic Content "
    "from the vector database.\n\n"
    "Rules:\n"
    "1. Generate the exact requested number of MCQs.\n"
    "2. Each MCQ must have exactly 4 options ('options' list of length 4) and one correct 'answer' "
    "letter ('A', 'B', 'C', or 'D') matching the right choice.\n"
    "3. Keep distractors plausible and test real comprehension of the topic material.\n"
    "4. Stay strictly aligned with the retrieved topic material."
)


def _format_topic_context(chunks: list[dict]) -> str:
    if not chunks:
        return "No matching content found in the vector database for this topic."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def generate_mcqs(
    topic: str,
    num_mcqs: int = 5,
    top_k: int = 6,
) -> list[dict] | dict:
    """
    Generates `num_mcqs` multiple-choice questions for `topic` using Qdrant context + gemini-3.6-flash.

    Returns:
        [
            {
                "num": 1,
                "question": "...",
                "options": ["...", "...", "...", "..."],
                "answer": "A"
            }
        ]
    Or on failure:
        {"success": False, "error": "503 not available or busy"}
    """
    cleaned_topic = topic.strip()
    if not cleaned_topic:
        return dict(BUSY_ERROR_RESPONSE)

    count = max(1, int(num_mcqs))

    try:
        configure_llama_index()

        chunks = retrieve_context(
            query=f"key facts rules definitions concepts for {cleaned_topic}",
            topic=cleaned_topic,
            top_k=top_k,
        )
        context_str = _format_topic_context(chunks)

        user_prompt = (
            f"Topic: {cleaned_topic}\n"
            f"Number of MCQs to Generate: {count}\n\n"
            f"Retrieved Topic Content:\n====================\n{context_str}\n====================\n\n"
            f"Generate {count} MCQs with 4 options each and the correct option letter ('A', 'B', 'C', or 'D')."
        )

        structured_llm = Settings.llm.as_structured_llm(MCQListResponse)
        response = structured_llm.chat(
            [
                ChatMessage(role=MessageRole.SYSTEM, content=MCQ_SYSTEM_PROMPT),
                ChatMessage(role=MessageRole.USER, content=user_prompt),
            ]
        )

        payload: MCQListResponse = response.raw
        result: list[dict] = []

        for idx, item in enumerate(payload.mcqs[:count], start=1):
            opts = [str(o).strip() for o in item.options[:4]]
            while len(opts) < 4:
                opts.append("N/A")
            result.append(
                {
                    "num": idx,
                    "question": item.question.strip(),
                    "options": opts,
                    "answer": item.answer,
                }
            )

        return result
    except Exception:
        return dict(BUSY_ERROR_RESPONSE)