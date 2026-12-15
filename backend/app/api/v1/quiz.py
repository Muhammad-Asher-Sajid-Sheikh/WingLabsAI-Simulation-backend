"""Non-repeating adaptive MCQs. Planned: GET /quiz/start, POST /quiz/{attempt}/submit."""
from fastapi import APIRouter

router = APIRouter(prefix="/quiz", tags=["quiz"])

# TODO: endpoints are added in their own step.
