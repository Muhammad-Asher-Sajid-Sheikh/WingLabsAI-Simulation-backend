"""Page reads, points, streak. Planned: POST /progress/pages/{id}/read, GET /progress/summary."""
from fastapi import APIRouter

router = APIRouter(prefix="/progress", tags=["progress"])

# TODO: endpoints are added in their own step.
