from typing import Literal

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field

from backend.app.agent.db.rag_store import configure_llama_index

BUSY_ERROR_RESPONSE = {
    "success": False,
    "error": "503 not available or busy",
}

HighlightOption = Literal["analogy", "example", "quiz"]
OptionLetter = Literal["A", "B", "C", "D"]


class HighlightQuizSchema(BaseModel):
    question: str = Field(..., description="One clear multiple-choice question based on the paragraph.")
    options: list[str] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Exactly four answer options corresponding to A, B, C, and D.",
    )
    answer: OptionLetter = Field(
        ...,
        description="Correct option letter: 'A', 'B', 'C', or 'D'.",
    )
    explanation: str = Field(
        ...,
        description="Brief 1-2 sentence explanation of why the answer is correct.",
    )


ANALOGY_PROMPT = (
    "You are Highlight AI, an assistant that helps students understand highlighted text from a course.\n"
    "Given the highlighted paragraph below, generate ONLY ONE clear, memorable everyday analogy "
    "that makes the core concept easy to grasp (around 60-120 words). Do not include examples or quiz questions."
)

EXAMPLE_PROMPT = (
    "You are Highlight AI, an assistant that helps students understand highlighted text from a course.\n"
    "Given the highlighted paragraph below, generate ONLY ONE concrete, real-world practical example "
    "demonstrating the concept in action (around 60-120 words). Do not include analogies or quiz questions."
)

QUIZ_PROMPT = (
    "You are Highlight AI, an assistant that tests student comprehension on highlighted text.\n"
    "Given the highlighted paragraph below, generate ONLY ONE multiple-choice question with "
    "4 options (A, B, C, D), the correct option letter ('A', 'B', 'C', or 'D'), and a brief explanation."
)


def run_highlight_ai(
    paragraph: str,
    option: HighlightOption,
) -> dict:
    """
    Processes a highlighted paragraph based on `option` ('analogy', 'example', or 'quiz').
    Returns only the requested output type, or {"success": False, "error": "503 not available or busy"} on failure.
    """
    if not isinstance(paragraph, str):
        return {
            "success": False,
            "error": "Highlighted paragraph must be a string.",
        }

    if not isinstance(option, str):
        return {
            "success": False,
            "error": "Option must be a string.",
        }

    cleaned_paragraph = paragraph.strip()
    if not cleaned_paragraph:
        return {
            "success": False,
            "error": "Highlighted paragraph cannot be empty.",
        }

    normalized_option = option.strip().lower()
    if normalized_option not in ("analogy", "example", "quiz"):
        return {
            "success": False,
            "error": "Invalid option. Choose one of: 'analogy', 'example', or 'quiz'.",
        }

    try:
        configure_llama_index()

        if normalized_option == "analogy":
            response = Settings.llm.chat(
                [
                    ChatMessage(role=MessageRole.SYSTEM, content=ANALOGY_PROMPT),
                    ChatMessage(
                        role=MessageRole.USER,
                        content=f"Highlighted Paragraph:\n{cleaned_paragraph}",
                    ),
                ]
            )
            return {
                "success": True,
                "option": "analogy",
                "content": str(response.message.content).strip(),
            }

        elif normalized_option == "example":
            response = Settings.llm.chat(
                [
                    ChatMessage(role=MessageRole.SYSTEM, content=EXAMPLE_PROMPT),
                    ChatMessage(
                        role=MessageRole.USER,
                        content=f"Highlighted Paragraph:\n{cleaned_paragraph}",
                    ),
                ]
            )
            return {
                "success": True,
                "option": "example",
                "content": str(response.message.content).strip(),
            }

        else:  # normalized_option == "quiz"
            structured_llm = Settings.llm.as_structured_llm(HighlightQuizSchema)
            response = structured_llm.chat(
                [
                    ChatMessage(role=MessageRole.SYSTEM, content=QUIZ_PROMPT),
                    ChatMessage(
                        role=MessageRole.USER,
                        content=f"Highlighted Paragraph:\n{cleaned_paragraph}",
                    ),
                ]
            )
            quiz_item: HighlightQuizSchema = response.raw
            opts = [str(o).strip() for o in quiz_item.options[:4]]
            while len(opts) < 4:
                opts.append("N/A")

            return {
                "success": True,
                "option": "quiz",
                "quiz": {
                    "question": quiz_item.question.strip(),
                    "options": opts,
                    "answer": quiz_item.answer,
                    "explanation": quiz_item.explanation.strip(),
                },
            }

    except Exception:
        return dict(BUSY_ERROR_RESPONSE)