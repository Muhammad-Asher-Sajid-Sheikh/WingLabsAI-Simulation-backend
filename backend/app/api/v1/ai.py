"""AI helpers on highlighted text. Planned: POST /ai/analogy, POST /ai/example, POST /ai/quiz-from-text."""
from fastapi import APIRouter

router = APIRouter(prefix="/ai", tags=["ai"])

# TODO: endpoints are added in their own step.
