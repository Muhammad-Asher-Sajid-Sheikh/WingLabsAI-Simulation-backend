"""Prompts for generating course outlines and W3Schools-style lesson pages."""

SYSTEM = (
    "You are an expert technical educator who writes beginner-friendly tutorials in the style of "
    "W3Schools: short clear sections, simple language, and plenty of small practical examples."
)


def outline_prompt(topic: str, level: str, num_modules: int, pages_per_module: int) -> str:
    return f"""Design a complete course outline for the topic: "{topic}".
Audience level: {level}.

Requirements:
- Exactly {num_modules} modules, each with exactly {pages_per_module} pages (lessons).
- Modules progress logically from fundamentals to more advanced ideas.
- Each page title is short and specific (like a W3Schools page title, e.g. "Python Variables").
- The course description is 1-2 sentences.

Return JSON with: title, description, modules[{{title, pages[{{title}}]}}]."""


def page_prompt(course_title: str, module_title: str, page_title: str, outline_text: str, level: str) -> str:
    return f"""Write the lesson page "{page_title}" for the course "{course_title}" (module: "{module_title}").
Audience level: {level}.

Full course outline, so you stay consistent and do not repeat other pages:
{outline_text}

Format rules (Markdown only):
- Do NOT repeat the page title as a top-level heading; the UI shows it already.
- Start with a 2-3 sentence introduction.
- Use "##" headings for sections.
- Include 2-4 short code examples in fenced code blocks with a language tag, each followed by a one or two
  sentence explanation of what it does or prints. (For non-programming topics, use concrete examples instead.)
- Finish with a "## Key Takeaways" section of 3-5 bullet points.
- 350-600 words in total. No links, no images, no mention that you are an AI.
Return only the Markdown."""
