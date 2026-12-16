"""Prompts for the MCQ question bank."""

SYSTEM = (
    "You write high-quality multiple-choice questions for a learning platform. Questions must be "
    "unambiguous, factually correct, and each has exactly one correct option."
)

DIFFICULTY_HINTS = {
    1: "Level 1 (easiest): recall of basic definitions and simple facts.",
    2: "Level 2: understanding concepts; recognising correct usage or syntax.",
    3: "Level 3: applying ideas, e.g. predict the output of a short snippet or choose the right tool for a task.",
    4: "Level 4: analysis, e.g. find the bug, compare approaches, handle edge cases.",
    5: "Level 5 (hardest): tricky multi-concept reasoning and subtle details.",
}


def mcq_prompt(
    course_title: str,
    difficulty: int,
    count: int,
    page_snippets: list[tuple[str, str]],
    avoid_questions: list[str],
) -> str:
    sources = "\n\n".join(
        f"[Source {i}] Page: {title}\n{text}" for i, (title, text) in enumerate(page_snippets)
    )
    avoid = "\n".join(f"- {q}" for q in avoid_questions) or "(none yet)"
    return f"""Create {count} NEW multiple-choice questions for the course "{course_title}".

Difficulty: {DIFFICULTY_HINTS.get(difficulty, DIFFICULTY_HINTS[2])}

Base the questions on the source material below. Spread them across the sources.
Each question's "page_index" is the number of the source it is based on.

Rules:
- Exactly 4 options per question, all plausible, all different. Do NOT prefix options with letters like "A)".
- "correct_index" is the 0-based index (0-3) of the single correct option.
- "explanation" is 1-2 sentences saying why the correct answer is right.
- Do NOT repeat or closely paraphrase any of these existing questions:
{avoid}

Source material:
{sources}

Return JSON: {{"questions": [{{"page_index": 0, "question": "...", "options": ["...", "...", "...", "..."], "correct_index": 0, "explanation": "..."}}]}}"""
