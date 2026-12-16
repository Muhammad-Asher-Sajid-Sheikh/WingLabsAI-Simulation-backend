from typing import Optional

from llama_index.core import Settings
from llama_index.core.llms import ChatMessage, MessageRole
from pydantic import BaseModel, Field

from backend.app.agent.db.rag_store import configure_llama_index
from backend.app.agent.tools.rag_tool import retrieve_context

BUSY_ERROR_RESPONSE = {
    "success": False,
    "error": "503 not available or busy",
}


class SubNode(BaseModel):
    label: str = Field(..., description="Short concept label (2-6 words).")
    summary: str = Field(
        ...,
        description="1-line explanation or key fact for this sub-concept (max 20 words).",
    )
    children: list[str] = Field(
        default_factory=list,
        description="Optional leaf keywords, formulas, or examples under this sub-concept.",
    )


class MainBranch(BaseModel):
    label: str = Field(..., description="Main branch title (2-5 words).")
    summary: str = Field(
        ...,
        description="Brief 1-line overview of this branch (max 20 words).",
    )
    sub_branches: list[SubNode] = Field(
        default_factory=list,
        description="2 to 5 child concepts under this main branch.",
    )


class CrossConnection(BaseModel):
    from_concept: str = Field(..., description="Label of the source concept.")
    to_concept: str = Field(..., description="Label of the related concept.")
    relationship: str = Field(
        ...,
        description="Short verb/phrase describing how they connect (e.g., 'depends on', 'triggers').",
    )


class ConceptMapSchema(BaseModel):
    central_topic: str = Field(..., description="Core theme of the mind map (2-6 words).")
    overview: str = Field(
        ...,
        description="1-2 sentence high-level summary of the notes.",
    )
    branches: list[MainBranch] = Field(
        ...,
        description="3 to 7 primary branches radiating from the central topic.",
    )
    cross_connections: list[CrossConnection] = Field(
        default_factory=list,
        description="Optional cross-links between concepts in different branches.",
    )


CONCEPT_MAP_SYSTEM_PROMPT = (
    "You are an AI Concept Mapper that transforms lengthy, unstructured study notes into "
    "a clean, hierarchical visual mind map.\n\n"
    "Rules:\n"
    "1. Identify one clear 'central_topic' and organize the notes into 3 to 7 logical 'branches'.\n"
    "2. Break each main branch into concise 'sub_branches' (2-6 word labels) with crisp 1-line summaries.\n"
    "3. Keep node labels short and scannable so they render cleanly inside visual mind-map boxes.\n"
    "4. If Retrieved Reference Material is provided, ensure key terms and relationships align with it, "
    "while keeping the student's notes as the primary source."
)


def _format_reference_context(chunks: list[dict]) -> str:
    if not chunks:
        return "No additional database context provided."
    return "\n\n---\n\n".join(
        f"[Topic: {c.get('topic', 'general')} | Source: {c.get('source_file', 'unknown')}]\n"
        f"{c['content'].strip()}"
        for c in chunks
    )


def _build_graph_and_mermaid(concept_map: ConceptMapSchema) -> tuple[list[dict], list[dict], str]:
    nodes: list[dict] = []
    edges: list[dict] = []
    label_to_id: dict[str, str] = {}

    root_id = "node_0"
    nodes.append(
        {
            "id": root_id,
            "label": concept_map.central_topic,
            "level": 0,
            "summary": concept_map.overview,
        }
    )
    label_to_id[concept_map.central_topic.lower()] = root_id

    mermaid_lines = [
        "mindmap",
        f"  root(({_sanitize_mermaid(concept_map.central_topic)}))",
    ]

    counter = 1
    for branch in concept_map.branches:
        branch_id = f"node_{counter}"
        counter += 1
        nodes.append(
            {
                "id": branch_id,
                "label": branch.label,
                "level": 1,
                "summary": branch.summary,
            }
        )
        edges.append(
            {
                "source": root_id,
                "target": branch_id,
                "relation": "has_branch",
            }
        )
        label_to_id[branch.label.lower()] = branch_id
        mermaid_lines.append(f"    {_sanitize_mermaid(branch.label)}")

        for sub in branch.sub_branches:
            sub_id = f"node_{counter}"
            counter += 1
            nodes.append(
                {
                    "id": sub_id,
                    "label": sub.label,
                    "level": 2,
                    "summary": sub.summary,
                }
            )
            edges.append(
                {
                    "source": branch_id,
                    "target": sub_id,
                    "relation": "sub_concept",
                }
            )
            label_to_id[sub.label.lower()] = sub_id
            mermaid_lines.append(f"      {_sanitize_mermaid(sub.label)}")

            for leaf in sub.children:
                leaf_id = f"node_{counter}"
                counter += 1
                nodes.append(
                    {
                        "id": leaf_id,
                        "label": leaf,
                        "level": 3,
                        "summary": "",
                    }
                )
                edges.append(
                    {
                        "source": sub_id,
                        "target": leaf_id,
                        "relation": "detail",
                    }
                )
                label_to_id[leaf.lower()] = leaf_id
                mermaid_lines.append(f"        {_sanitize_mermaid(leaf)}")

    for link in concept_map.cross_connections:
        src = label_to_id.get(link.from_concept.lower())
        dst = label_to_id.get(link.to_concept.lower())
        if src and dst and src != dst:
            edges.append(
                {
                    "source": src,
                    "target": dst,
                    "relation": link.relationship,
                    "cross_link": True,
                }
            )

    return nodes, edges, "\n".join(mermaid_lines)


def _sanitize_mermaid(text: str) -> str:
    return text.replace("(", "[").replace(")", "]").replace('"', "'").strip()


def generate_concept_map(
    notes: str,
    topic: Optional[str] = None,
    top_k: int = 4,
) -> dict:
    """
    Converts lengthy notes into a structured visual mind map (nested tree, flat nodes/edges, and Mermaid syntax).
    Returns {"success": False, "error": "503 not available or busy"} if the model is unavailable.
    """
    cleaned_notes = notes.strip()
    if not cleaned_notes:
        return {
            "success": False,
            "error": "Notes text cannot be empty.",
        }

    try:
        configure_llama_index()

        reference_context = "No database topic specified."
        if topic:
            chunks = retrieve_context(
                query=cleaned_notes[:1000],
                topic=topic,
                top_k=top_k,
            )
            reference_context = _format_reference_context(chunks)

        user_prompt = (
            f"Optional Topic Filter: {topic or 'None'}\n\n"
            f"Retrieved Reference Material:\n====================\n{reference_context}\n====================\n\n"
            f"Student's Lengthy Notes:\n====================\n{cleaned_notes}\n====================\n\n"
            f"Convert these notes into a clear, well-organized visual mind map."
        )

        structured_llm = Settings.llm.as_structured_llm(ConceptMapSchema)
        response = structured_llm.chat(
            [
                ChatMessage(role=MessageRole.SYSTEM, content=CONCEPT_MAP_SYSTEM_PROMPT),
                ChatMessage(role=MessageRole.USER, content=user_prompt),
            ]
        )

        concept_map: ConceptMapSchema = response.raw
        nodes, edges, mermaid_diagram = _build_graph_and_mermaid(concept_map)

        return {
            "success": True,
            "central_topic": concept_map.central_topic,
            "overview": concept_map.overview,
            "tree": concept_map.model_dump(),
            "graph": {
                "nodes": nodes,
                "edges": edges,
            },
            "mermaid": mermaid_diagram,
        }
    except Exception:
        return dict(BUSY_ERROR_RESPONSE)