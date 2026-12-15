"""Certificates. Planned: POST /certificates/{course_id}, GET /certificates/{id}/pdf, GET /certificates/verify/{code}."""
from fastapi import APIRouter

router = APIRouter(prefix="/certificates", tags=["certificates"])

# TODO: endpoints are added in their own step.
