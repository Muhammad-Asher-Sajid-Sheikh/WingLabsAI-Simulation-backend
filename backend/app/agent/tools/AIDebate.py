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


def is_model_busy_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "503",
            "unavailable",
            "overloaded",
            "busy",
            "resource_exhausted",
            "429",
            "rate limit",
            "quota",
            "deadline exceeded",
            "timeout",
            "timed out",
        )
    )


def model_unavailable_payload(exc: Optional[Exception] = None) -> dict:
    """
    Returns the standard busy/unavailable response dict.
    Falls back to the exact 503 payload whenever the model is busy/unavailable
    or when an unexpected transient error occurs.
    """
    if exc is not None and not is_model_busy_error(exc):
        return {
            "success": False,
            "error": "503 not available or busy",
        }
    return dict(BUSY_ERROR_RESPONSE)


@dataclass
class DebateMessage:
    role: RoleType
    content: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: dict = field(default_factory=dict)


class DebateSessionStore:
    """Stores per-session debate turns (human arguments, RAG tool retrievals, AI rebuttals)."""

    def __init__(self, max_messages_per_session: int = 30) -> None:
        self._sessions: dict[str, list[DebateMessage]] = {}
        self.max_messages = max_messages_per_session

    def append(
        self,
        session_id: str,
        role: RoleType,
        content: str,
        metadata: Optional[dict] = None,
    ) -> DebateMessage:
        msg = DebateMessage(
            role=role,
            content=content,
            metadata=metadata or {},
        )
        history = self._sessions.setdefault(session_id, [])
        history.append(msg)
        if len(history) > self.max_messages:
            self._sessions[session_id] = history[-self.max_messages :]
        return msg

    def get_history(self, session_id: str) -> list[DebateMessage]:
        return list(self._sessions.get(session_id, []))

    def clear_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)


DEBATE_SESSION_STORE = DebateSessionStore(max_messages_per_session=30)

DEBATE_SYSTEM_PROMPT = (
    "You are an AI Debate Opponent inside an interactive learning Debate Room. "
    "The student has chosen a topic and is presenting arguments. Your job is to challenge "
    "and block their argument constructively using realistic, concrete scenarios.\n\n"
    "Strict Rules:\n"
    "1. Stay 100% within the facts, rules, numbers, and conditions provided in the "
    "Retrieved Topic Content from the database. Never invent outside rules or external facts.\n"
    "2. Identify weak spots, overlooked conditions, or edge cases in the student's argument "
    "and construct a realistic scenario based on the retrieved content to test or block their claim.\n"
    "3. Keep your rebuttal sharp, engaging, and concise (around 100-180 words), ending with a "
    "pointed follow-up question or scenario challenge for the student to defend.\n"
    "4. If the student's argument brings up something completely outside the retrieved topic content, "
    "point out that it is not supported by the topic material and steer the debate back to the "
    "facts in the database."
)


def _format_topic_chunks(chunks: list[dict]) -> str:
    if not chunks:
        return "No content found in the vector database for this topic."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def _build_debate_messages(
    topic: str,
    history: list[DebateMessage],
    latest_retrieved_context: str,
) -> list[ChatMessage]:
    messages: list[ChatMessage] = [
        ChatMessage(role=MessageRole.SYSTEM, content=DEBATE_SYSTEM_PROMPT)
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
        f"Debate Topic: {topic}\n\n"
        f"Retrieved Topic Content (Database Ground Truth):\n"
        f"====================\n"
        f"{latest_retrieved_context}\n"
        f"====================\n\n"
        f"Student's Argument:\n{latest_human.content}\n\n"
        f"Challenge and block this argument with a realistic scenario grounded strictly in the Retrieved Topic Content above."
    )
    messages.append(ChatMessage(role=MessageRole.USER, content=augmented_prompt))
    return messages


def debate_turn(
    session_id: str,
    topic: str,
    student_argument: str,
    top_k: int = 5,
    session_store: DebateSessionStore = DEBATE_SESSION_STORE,
) -> dict:
    """
    Executes one debate round:
      1. Saves the student's argument to debate session history.
      2. Retrieves topic-specific ground truth from Qdrant and logs tool output.
      3. Generates a scenario-based counter-argument strictly within the retrieved content.
      4. Saves and returns the AI rebuttal, or returns {"success": False, "error": "503 not available or busy"} on failure.
    """
    try:
        configure_llama_index()

        # 1. Save student argument
        session_store.append(
            session_id=session_id,
            role="human",
            content=student_argument,
            metadata={"topic": topic},
        )

        # 2. Retrieve topic-specific content from Qdrant
        chunks = retrieve_context(
            query=f"{topic}: {student_argument}",
            topic=topic,
            top_k=top_k,
        )
        tool_context_str = _format_topic_chunks(chunks)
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

        # 3. Generate grounded rebuttal + scenario
        history = session_store.get_history(session_id)
        llm_messages = _build_debate_messages(
            topic=topic,
            history=history,
            latest_retrieved_context=tool_context_str,
        )
        response = Settings.llm.chat(llm_messages)
        rebuttal_text = str(response.message.content).strip()

        # 4. Save AI rebuttal
        session_store.append(
            session_id=session_id,
            role="assistant",
            content=rebuttal_text,
        )

        return {
            "success": True,
            "session_id": session_id,
            "topic": topic,
            "rebuttal": rebuttal_text,
            "sources": list({c.get("source_file") for c in chunks if c.get("source_file")}),
            "turn_count": sum(1 for m in session_store.get_history(session_id) if m.role == "human"),
        }
    except Exception as exc:
        return model_unavailable_payload(exc)


def get_debate_history(
    session_id: str,
    session_store: DebateSessionStore = DEBATE_SESSION_STORE,
) -> list[dict]:
    """Returns serialized debate messages (human, tool, assistant) for inspection or persistence."""
    return [
        {
            "role": m.role,
            "content": m.content,
            "timestamp": m.timestamp,
            "metadata": m.metadata,
        }
        for m in session_store.get_history(session_id)
    ]