"""Checks your Gemini key: lists usable models and makes one test call.
Run from the backend/ folder:  python -m scripts.check_gemini
"""
import httpx

from app.core.config import settings
from app.services.ai_service import API_BASE, AIServiceError, generate_text


def main() -> None:
    if not settings.GEMINI_API_KEY:
        print("GEMINI_API_KEY is empty. Put it in backend/.env first.")
        return

    print("1) Models your key can use for generateContent:")
    resp = httpx.get(
        f"{API_BASE}/models",
        headers={"x-goog-api-key": settings.GEMINI_API_KEY},
        params={"pageSize": 200},
        timeout=30,
    )
    if resp.status_code != 200:
        print(f"   models.list failed: HTTP {resp.status_code} {resp.text[:300]}")
        return
    names = sorted(
        m["name"].removeprefix("models/")
        for m in resp.json().get("models", [])
        if "generateContent" in m.get("supportedGenerationMethods", [])
    )
    for n in names:
        print("   -", n)

    print(f"\n2) Test call with GEMINI_MODEL={settings.GEMINI_MODEL!r} ...")
    try:
        print("   Reply:", generate_text("Reply with exactly: Gemini is working", temperature=0))
    except AIServiceError as exc:
        print("   FAILED:", exc)
        print("   Pick a model from the list above and set GEMINI_MODEL in .env")


if __name__ == "__main__":
    main()
