from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
import math

from app.api.v1.router import api_router
from app.core.config import settings
from app.services.ai_service import AIServiceError

app = FastAPI(title=settings.APP_NAME, version="1.0.0")


@app.middleware("http")
async def add_private_network_access_header(request: Request, call_next):
    response = await call_next(request)
    if request.headers.get("access-control-request-private-network") == "true":
        response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response


# origins = list(dict.fromkeys([
#     *settings.cors_origins_list,
#     "https://winglabsai-frontend-web.ashersajid07.workers.dev",
#     "https://html-classic.itch.zone",
#     "https://itch.io",
#     "http://localhost:5173",
# ]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://html-classic.itch.zone",
        "https://itch.io",
        "https://winglabsai-frontend-web.ashersajid07.workers.dev",
        "http://localhost:5173",
    ],
    allow_credentials=False,
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(api_router, prefix="/api/v1")


def _json_safe_validation_value(value):
    if isinstance(value, float) and not math.isfinite(value):
        if math.isnan(value):
            return "NaN"
        return "Infinity" if value > 0 else "-Infinity"
    if isinstance(value, dict):
        return {key: _json_safe_validation_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe_validation_value(item) for item in value]
    return value


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors = _json_safe_validation_value(exc.errors())
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


@app.exception_handler(AIServiceError)
async def ai_error_handler(request: Request, exc: AIServiceError):
    """Gemini problems (quota, network, bad output) become a clean 503 the frontend can show."""
    return JSONResponse(status_code=503, content={"detail": f"The AI service is unavailable right now: {exc}"})


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "app": settings.APP_NAME}
