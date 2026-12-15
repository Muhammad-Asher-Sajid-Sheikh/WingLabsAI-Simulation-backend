"""Courses, modules, pages (AI-generated notes). Planned: GET /courses, GET /courses/{slug}, GET /courses/pages/{id}."""
from fastapi import APIRouter

router = APIRouter(prefix="/courses", tags=["courses"])

# TODO: endpoints are added in their own step.
