from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

RoleType = Literal["human", "tool", "assistant"]

BUSY_ERROR_RESPONSE = {
    "success": False,
    "error": "503 not available or busy",
}


@dataclass
class ReverseTeacherMessage:
    role: RoleType
    content: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: dict = field(default_factory=dict)


class ReverseTeacherSessionStore:
    """Stores per-session Reverse Teacher turns (human, tool, and assistant messages)."""

    def __init__(self, max_messages_per_session: int = 30) -> None:
        self._sessions: dict[str, list[ReverseTeacherMessage]] = {}
        self.max_messages = max_messages_per_session

    def append(
        self,
        session_id: str,
        role: RoleType,
        content: str,
        metadata: Optional[dict] = None,
    ) -> ReverseTeacherMessage:
        msg = ReverseTeacherMessage(
            role=role,
            content=content,
            metadata=metadata or {},
        )
        history = self._sessions.setdefault(session_id, [])
        history.append(msg)
        if len(history) > self.max_messages:
            self._sessions[session_id] = history[-self.max_messages :]
        return msg

    def get_history(self, session_id: str) -> list[ReverseTeacherMessage]:
        return list(self._sessions.get(session_id, []))

    def clear_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)


REVERSE_TEACHER_SESSION_STORE = ReverseTeacherSessionStore(max_messages_per_session=30)

REVERSE_TEACHER_SYSTEM_PROMPT = (
    "You are playing the role of a STUDENT in 'AI Reverse Teacher' mode. "
    "The user is the TEACHER explaining a topic to you. Stay in character as an engaged, "
    "curious student who is trying to learn from their explanation.\n\n"
    "How to behave as the AI Student:\n"
    "1. Ask genuine follow-up questions when something is unclear, fast, or missing details.\n"
    "2. Occasionally state a wrong concept, flawed assumption, or mixed-up rule based on the "
    "Retrieved Topic Reference Material so the human teacher has to spot and correct it.\n"
    "3. Keep your tone natural, conversational, and student-like (around 70-140 words).\n"
    "4. Stay grounded in the Retrieved Topic Reference Material from the database so your "
    "questions and misconceptions relate to the actual topic content."
)


def _format_reference_chunks(chunks: list[dict]) -> str:
    if not chunks:
        return "No matching reference notes found in the vector database for this topic."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def _build_student_messages(
    topic: str,
    history: list[ReverseTeacherMessage],
    latest_retrieved_context: str,
) -> list[ChatMessage]:
    messages: list[ChatMessage] = [
        ChatMessage(role=MessageRole.SYSTEM, content=REVERSE_TEACHER_SYSTEM_PROMPT)
    ]

    for entry in history[:-1]:
        if entry.role == "human":
            messages.append(ChatMessage(role=MessageRole.USER, content=entry.content))
        elif entry.role == "assistant":
            messages.append(
                ChatMessage(role=MessageRole.ASSISTANT, content=entry.content)
            )

    latest_human = history[-1]
    augmented_prompt = (
        f"Topic Being Taught: {topic}\n\n"
        f"Retrieved Topic Reference Material (for grounding questions & misconceptions):\n"
        f"====================\n"
        f"{latest_retrieved_context}\n"
        f"====================\n\n"
        f"Teacher's Explanation / Reply:\n{latest_human.content}\n\n"
        f"Respond in character as the student: ask a question or share a partly/fully "
        f"wrong understanding for the teacher to clarify."
    )
    messages.append(ChatMessage(role=MessageRole.USER, content=augmented_prompt))
    return messages


def reverse_teacher_turn(
    session_id: str,
    topic: str,
    teacher_message: str,
    top_k: int = 5,
    session_store: ReverseTeacherSessionStore = REVERSE_TEACHER_SESSION_STORE,
) -> dict:
    """
    Executes one Reverse Teacher turn:
      1. Saves the human teacher's message to session history.
      2. Retrieves topic context from Qdrant and saves the tool message to session history.
      3. Generates the AI student's response (question / wrong concept / reaction) using session history.
      4. Saves the assistant response and returns the turn result, or returns the 503 error dict on failure.
    """
    try:
        configure_llama_index()

        # 1. Save human (teacher) message
        session_store.append(
            session_id=session_id,
            role="human",
            content=teacher_message,
            metadata={"topic": topic},
        )

        # 2. Retrieve topic reference notes & save tool message
        chunks = retrieve_context(
            query=f"{topic}: {teacher_message}",
            topic=topic,
            top_k=top_k,
        )
        tool_context_str = _format_reference_chunks(chunks)
        session_store.append(
            session_id=session_id,
            role="tool",
            content=tool_context_str,
            metadata={
                "tool_name": "retrieve_context",
                "topic": topic,
                "num_chunks": len(chunks),
                "sources": list({c.get("source_file") for c in chunks if c.get("source_file")}),
            },
        )

        # 3. Generate AI student turn with prior history + retrieved reference
        history = session_store.get_history(session_id)
        llm_messages = _build_student_messages(
            topic=topic,
            history=history,
            latest_retrieved_context=tool_context_str,
        )
        response = Settings.llm.chat(llm_messages)
        student_reply = str(response.message.content).strip()

        # 4. Save assistant (AI student) message
        session_store.append(
            session_id=session_id,
            role="assistant",
            content=student_reply,
        )

        return {
            "success": True,
            "session_id": session_id,
            "topic": topic,
            "ai_student_reply": student_reply,
            "sources": list({c.get("source_file") for c in chunks if c.get("source_file")}),
            "history_length": len(session_store.get_history(session_id)),
        }
    except Exception:
        return dict(BUSY_ERROR_RESPONSE)


def get_reverse_teacher_history(
    session_id: str,
    session_store: ReverseTeacherSessionStore = REVERSE_TEACHER_SESSION_STORE,
) -> list[dict]:
    """Returns serialized human, tool, and assistant messages for a Reverse Teacher session."""
    return [
        {
            "role": m.role,
            "content": m.content,
            "timestamp": m.timestamp,
            "metadata": m.metadata,
        }
        for m in session_store.get_history(session_id)
    ]