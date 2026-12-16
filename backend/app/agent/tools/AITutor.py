from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

RoleType = Literal["human", "tool", "assistant"]


@dataclass
class SessionMessage:
    role: RoleType
    content: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: dict = field(default_factory=dict)


class TutorSessionStore:
    """In-memory session history store keeping human, tool, and assistant messages."""

    def __init__(self, max_messages_per_session: int = 30) -> None:
        self._sessions: dict[str, list[SessionMessage]] = {}
        self.max_messages = max_messages_per_session

    def append(
        self,
        session_id: str,
        role: RoleType,
        content: str,
        metadata: Optional[dict] = None,
    ) -> SessionMessage:
        msg = SessionMessage(
            role=role,
            content=content,
            metadata=metadata or {},
        )
        history = self._sessions.setdefault(session_id, [])
        history.append(msg)
        if len(history) > self.max_messages:
            self._sessions[session_id] = history[-self.max_messages :]
        return msg

    def get_history(self, session_id: str) -> list[SessionMessage]:
        return list(self._sessions.get(session_id, []))

    def clear_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)


# Shared store instance across requests
SESSION_STORE = TutorSessionStore(max_messages_per_session=30)

TUTOR_SYSTEM_PROMPT = (
    "You are an AI Personal Tutor embedded inside an online course. "
    "Explain concepts clearly, step-by-step, using intuitive examples and structured breakdowns "
    "tailored to what the student has already asked in this session.\n\n"
    "Rules:\n"
    "1. Ground your explanation primarily in the retrieved course material provided in the tool context.\n"
    "2. If the student asks a follow-up (e.g., 'explain that again' or 'give an example'), use the session "
    "conversation history to maintain continuity.\n"
    "3. If the retrieved course material does not cover part of the question, explicitly mention what is "
    "not in the course notes before giving a brief, helpful general explanation."
)


def _format_retrieved_chunks(chunks: list[dict]) -> str:
    if not chunks:
        return "No matching course material was found in the knowledge base."

    formatted = []
    for idx, chunk in enumerate(chunks, start=1):
        source = chunk.get("source_file", "unknown")
        topic = chunk.get("topic", "general")
        score = chunk.get("score")
        score_str = f"{score:.3f}" if isinstance(score, float) else "n/a"
        formatted.append(
            f"[Chunk {idx} | topic={topic} | source={source} | score={score_str}]\n"
            f"{chunk['content'].strip()}"
        )
    return "\n\n---\n\n".join(formatted)


def _build_llm_messages(
    history: list[SessionMessage],
    latest_retrieved_context: str,
) -> list[ChatMessage]:
    messages: list[ChatMessage] = [
        ChatMessage(role=MessageRole.SYSTEM, content=TUTOR_SYSTEM_PROMPT)
    ]

    # Replay prior human & assistant turns for conversational continuity
    for entry in history[:-1]:
        if entry.role == "human":
            messages.append(ChatMessage(role=MessageRole.USER, content=entry.content))
        elif entry.role == "assistant":
            messages.append(
                ChatMessage(role=MessageRole.ASSISTANT, content=entry.content)
            )

    # Latest user turn paired with the freshly retrieved tool context
    latest_human = history[-1]
    augmented_user_prompt = (
        f"Retrieved Course Material (RAG Tool Output):\n"
        f"====================\n"
        f"{latest_retrieved_context}\n"
        f"====================\n\n"
        f"Student Question:\n{latest_human.content}"
    )
    messages.append(ChatMessage(role=MessageRole.USER, content=augmented_user_prompt))
    return messages


def ask_personal_tutor(
    session_id: str,
    user_message: str,
    course_topic: Optional[str] = None,
    top_k: int = 4,
    session_store: TutorSessionStore = SESSION_STORE,
) -> dict:
    """
    Runs one turn of the AI Personal Tutor:
      1. Saves the human message to session history.
      2. Calls the RAG retriever tool and saves the tool output to session history.
      3. Generates a clear explanation with gemini-3.6-flash using prior session history + RAG context.
      4. Saves the assistant response to session history and returns the full turn payload.
    """
    configure_llama_index()

    # 1. Save human message
    session_store.append(
        session_id=session_id,
        role="human",
        content=user_message,
        metadata={"course_topic": course_topic},
    )

    # 2. Retrieve course context & save tool message
    chunks = retrieve_context(
        query=user_message,
        topic=course_topic,
        top_k=top_k,
    )
    tool_context_str = _format_retrieved_chunks(chunks)
    session_store.append(
        session_id=session_id,
        role="tool",
        content=tool_context_str,
        metadata={
            "tool_name": "retrieve_context",
            "course_topic": course_topic,
            "num_chunks": len(chunks),
            "sources": list({c.get("source_file") for c in chunks if c.get("source_file")}),
        },
    )

    # 3. Generate explanation with session history + retrieved context
    history = session_store.get_history(session_id)
    llm_messages = _build_llm_messages(
        history=history,
        latest_retrieved_context=tool_context_str,
    )
    response = Settings.llm.chat(llm_messages)
    answer_text = str(response.message.content).strip()

    # 4. Save assistant reply
    session_store.append(
        session_id=session_id,
        role="assistant",
        content=answer_text,
    )

    return {
        "session_id": session_id,
        "answer": answer_text,
        "sources": list({c.get("source_file") for c in chunks if c.get("source_file")}),
        "history_length": len(session_store.get_history(session_id)),
    }


def get_tutor_session_history(
    session_id: str,
    session_store: TutorSessionStore = SESSION_STORE,
) -> list[dict]:
    """Returns serialized human, tool, and assistant messages for inspection or persistence."""
    return [
        {
            "role": m.role,
            "content": m.content,
            "timestamp": m.timestamp,
            "metadata": m.metadata,
        }
        for m in session_store.get_history(session_id)
    ]