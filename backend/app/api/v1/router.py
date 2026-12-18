from fastapi import APIRouter

from app.api.v1 import ai, auth, certificates, courses, profile, progress, projects, puzzle, quiz, simulation, time_travel

api_router = APIRouter()
for module in (auth, profile, courses, progress, ai, quiz, certificates, projects, simulation, time_travel, puzzle):
    api_router.include_router(module.router)
