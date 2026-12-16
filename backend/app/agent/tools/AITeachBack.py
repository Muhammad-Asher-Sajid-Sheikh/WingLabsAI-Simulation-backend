from typing import Literal, Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

BUSY_ERROR_RESPONSE = {
    "success": False,
    "error": "503 not available or busy",
}

MasteryLevel = Literal["Needs Review", "Developing", "Proficient", "Mastered"]


class TeachBackEvaluation(BaseModel):
    understanding_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Overall comprehension score from 0 to 100 based on accuracy and completeness.",
    )
    mastery_level: MasteryLevel = Field(
        ...,
        description="Mastery tier: 'Needs Review' (<50), 'Developing' (50-74), 'Proficient' (75-89), or 'Mastered' (90-100).",
    )
    summary_feedback: str = Field(
        ...,
        description="Encouraging 2-3 sentence overall evaluation of how well the student taught the concept.",
    )
    what_you_got_right: list[str] = Field(
        default_factory=list,
        description="Specific points or ideas the student explained accurately.",
    )
    misconceptions_or_errors: list[str] = Field(
        default_factory=list,
        description="Specific factual or conceptual mistakes in the student's explanation, with corrections.",
    )
    missing_key_concepts: list[str] = Field(
        default_factory=list,
        description="Important concepts from the course topic material that the student omitted.",
    )
    improved_explanation: str = Field(
        ...,
        description="A clear, well-structured 3-5 sentence model explanation of the topic in simple language.",
    )
    follow_up_question: str = Field(
        ...,
        description="One targeted follow-up question to probe a weak spot or missing detail.",
    )


TEACH_BACK_SYSTEM_PROMPT = (
    "You are an AI Teach-Back Evaluator using the Feynman Technique. "
    "A student is explaining a course topic in their own words to prove their understanding. "
    "Evaluate their explanation fairly, encouragingly, and rigorously against the "
    "Retrieved Topic Reference Material from the database.\n\n"
    "Rules:\n"
    "1. Reward clear, intuitive explanations in the student's own words — do not penalize them "
    "for using simpler phrasing as long as the underlying concept is accurate.\n"
    "2. Identify any factual errors, wrong numbers/conditions, or conceptual misunderstandings "
    "by comparing directly against the Retrieved Topic Reference Material.\n"
    "3. Highlight key points from the reference material that the student forgot to mention.\n"
    "4. Provide a crisp 'improved_explanation' and one 'follow_up_question' to help them close their knowledge gap."
)


def _format_reference_context(chunks: list[dict]) -> str:
    if not chunks:
        return "No matching reference material found in the vector database for this topic."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def evaluate_teach_back(
    topic: str,
    student_explanation: str,
    top_k: int = 6,
) -> dict:
    """
    Evaluates a student's own-words explanation of a topic against Qdrant ground truth.
    Returns {"success": False, "error": "503 not available or busy"} if the model is unavailable.
    """
    cleaned_explanation = student_explanation.strip()
    if not cleaned_explanation:
        return {
            "success": False,
            "error": "Student explanation cannot be empty.",
        }

    try:
        configure_llama_index()

        chunks = retrieve_context(
            query=f"{topic}: {cleaned_explanation[:800]}",
            topic=topic,
            top_k=top_k,
        )
        reference_context = _format_reference_context(chunks)

        user_prompt = (
            f"Topic Being Taught: {topic}\n\n"
            f"Retrieved Topic Reference Material (Database Ground Truth):\n"
            f"====================\n"
            f"{reference_context}\n"
            f"====================\n\n"
            f"Student's Explanation (in their own words):\n"
            f"====================\n"
            f"{cleaned_explanation}\n"
            f"====================\n\n"
            f"Evaluate the student's understanding and provide structured feedback."
        )

        structured_llm = Settings.llm.as_structured_llm(TeachBackEvaluation)
        response = structured_llm.chat(
            [
                ChatMessage(role=MessageRole.SYSTEM, content=TEACH_BACK_SYSTEM_PROMPT),
                ChatMessage(role=MessageRole.USER, content=user_prompt),
            ]
        )

        evaluation: TeachBackEvaluation = response.raw
        return {
            "success": True,
            "topic": topic,
            **evaluation.model_dump(),
            "sources": list({c.get("source_file") for c in chunks if c.get("source_file")}),
        }
    except Exception:
        return dict(BUSY_ERROR_RESPONSE)