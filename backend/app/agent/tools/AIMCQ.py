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
    explanation: str = Field(
        ...,
        description="A concise explanation grounded in the retrieved topic content.",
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
    "3. Add a concise 'explanation' for every MCQ that explains why the answer is correct.\n"
    "4. Keep distractors plausible and test real comprehension of the topic material.\n"
    "5. Stay strictly aligned with the Retrieved Topic Content. Do not use outside knowledge.\n"
    "6. Do not answer from general aviation knowledge when the retrieved context does not support the question.\n"
    "7. Return only information supported by the retrieved context."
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
    if not isinstance(topic, str):
        return {
            "success": False,
            "error": "Topic must be a non-empty string.",
        }

    cleaned_topic = topic.strip()
    if not cleaned_topic:
        return {
            "success": False,
            "error": "Topic cannot be empty.",
        }

    if isinstance(num_mcqs, bool) or not isinstance(num_mcqs, int):
        return {
            "success": False,
            "error": "Number of MCQs must be a positive integer.",
        }

    if num_mcqs < 1:
        return {
            "success": False,
            "error": "Number of MCQs must be at least 1.",
        }

    count = num_mcqs

    try:
        configure_llama_index()

        chunks = retrieve_context(
            query=f"key facts rules definitions concepts for {cleaned_topic}",
            topic=cleaned_topic,
            top_k=top_k,
        )
        if not chunks:
            return {
                "success": False,
                "error": f"Topic not found in the aviation RAG collection: {cleaned_topic}",
            }

        context_str = _format_topic_context(chunks)

        user_prompt = (
            f"Topic: {cleaned_topic}\n"
            f"Number of MCQs to Generate: {count}\n\n"
            f"Retrieved Topic Content:\n====================\n{context_str}\n====================\n\n"
            f"Generate exactly {count} MCQs using only the Retrieved Topic Content above.\n"
            f"Each MCQ must have 4 options, a correct option letter ('A', 'B', 'C', or 'D'), "
            f"and a concise explanation that cites or restates the supporting context."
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
                    "explanation": item.explanation.strip(),
                }
            )

        return result
    except Exception:
        return dict(BUSY_ERROR_RESPONSE)