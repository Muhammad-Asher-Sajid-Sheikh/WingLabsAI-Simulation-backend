import hashlib
import re


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", text.lower())).strip()


def question_hash(question_text: str) -> str:
    """Stable hash used to stop duplicate MCQs entering the question bank."""
    return hashlib.sha256(normalize_text(question_text).encode("utf-8")).hexdigest()
