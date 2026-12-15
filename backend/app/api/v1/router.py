from fastapi import APIRouter

from app.api.v1 import ai, auth, certificates, courses, profile, progress, projects, quiz

api_router = APIRouter()
for module in (auth, profile, courses, progress, ai, quiz, certificates, projects):
    api_router.include_router(module.router)
