"""Project labs with AI review. Planned: GET /projects, POST /projects/{id}/submit."""
from fastapi import APIRouter

router = APIRouter(prefix="/projects", tags=["projects"])

# TODO: endpoints are added in their own step.
