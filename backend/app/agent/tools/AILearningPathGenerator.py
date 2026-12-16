from typing import Literal, Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field, field_validator

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

SkillLevel = Literal["Beginner", "Intermediate", "Expert"]


class LearningPathStep(BaseModel):
    step: int = Field(..., ge=1, description="Sequential step number starting at 1.")
    name: str = Field(..., description="Short, clear milestone or module title.")
    description: str = Field(
        ...,
        description="What the student will learn and build in this step (maximum 200 words).",
    )
    level: SkillLevel = Field(
        ...,
        description="Difficulty tier: Beginner, Intermediate, or Expert.",
    )
    timeline: int = Field(
        ...,
        ge=1,
        description="Estimated duration in weeks for this step.",
    )
    key_topics: list[str] = Field(
        default_factory=list,
        description="3 to 5 concrete subtopics or milestones covered in this step.",
    )

    @field_validator("description")
    @classmethod
    def enforce_max_200_words(cls, value: str) -> str:
        words = value.strip().split()
        if len(words) > 200:
            return " ".join(words[:200]).rstrip(",;:") + "..."
        return value.strip()


class LearningPathResponse(BaseModel):
    steps: list[LearningPathStep]


ROADMAP_SYSTEM_PROMPT = (
    "You are an AI Learning Path Generator for an online learning platform. "
    "When a student enrolls in a course, generate a personalized, logical step-by-step "
    "learning roadmap grounded in the retrieved course material.\n\n"
    "Rules:\n"
    "1. Order steps progressively from foundational concepts to advanced mastery.\n"
    "2. Tailor starting depth and weekly timeline to the student's current level, goal, "
    "and target duration if provided.\n"
    "3. Keep every step's 'description' clear, actionable, and strictly under 200 words.\n"
    "4. Set 'level' strictly to one of: 'Beginner', 'Intermediate', or 'Expert'.\n"
    "5. Set 'timeline' as an integer number of weeks."
)


def _format_course_context(chunks: list[dict]) -> str:
    if not chunks:
        return "No specific course notes found; generate a standard structured roadmap for the course."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def generate_learning_path(
    course_name: str,
    course_topic: Optional[str] = None,
    current_level: SkillLevel = "Beginner",
    target_weeks: Optional[int] = None,
    weekly_hours: Optional[int] = None,
    learning_goal: Optional[str] = None,
    top_k: int = 8,
) -> list[dict]:
    """
    Generates a personalized course roadmap grounded in the course's RAG documents.
    Returns a list of dicts matching:
    [
        {
            "step": 1,
            "name": "...",
            "description": "... (<= 200 words)",
            "level": "Beginner",
            "timeline": 4,
            "key_topics": [...]
        }
    ]
    """
    configure_llama_index()

    # Pull broad syllabus/concept coverage from the course documents
    retrieval_query = f"{course_name} syllabus modules concepts fundamentals advanced topics"
    chunks = retrieve_context(
        query=retrieval_query,
        topic=course_topic,
        top_k=top_k,
    )
    course_context = _format_course_context(chunks)

    student_profile_lines = [
        f"- Course Name: {course_name}",
        f"- Student Starting Level: {current_level}",
    ]
    if target_weeks:
        student_profile_lines.append(
            f"- Target Total Duration: {target_weeks} weeks (distribute timeline weeks across steps to roughly match this)"
        )
    if weekly_hours:
        student_profile_lines.append(f"- Study Pace: ~{weekly_hours} hours/week")
    if learning_goal:
        student_profile_lines.append(f"- Student Goal: {learning_goal}")

    user_prompt = (
        f"Student Enrollment Profile:\n"
        + "\n".join(student_profile_lines)
        + f"\n\nRetrieved Course Material:\n====================\n{course_context}\n====================\n\n"
        + "Generate the personalized learning path steps now."
    )

    structured_llm = Settings.llm.as_structured_llm(LearningPathResponse)
    response = structured_llm.chat(
        [
            ChatMessage(role=MessageRole.SYSTEM, content=ROADMAP_SYSTEM_PROMPT),
            ChatMessage(role=MessageRole.USER, content=user_prompt),
        ]
    )

    roadmap: LearningPathResponse = response.raw
    # Normalize sequential step numbering just in case
    result = []
    for idx, item in enumerate(roadmap.steps, start=1):
        entry = item.model_dump()
        entry["step"] = idx
        result.append(entry)

    return result