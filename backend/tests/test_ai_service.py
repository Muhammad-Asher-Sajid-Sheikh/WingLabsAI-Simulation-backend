import httpx
import pytest
from pydantic import BaseModel

from app.services.ai_service import AIServiceError


class Q(BaseModel):
    question: str
    options: list[str]


def _ok(text: str) -> httpx.Response:
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


def test_text_retries_on_429_then_succeeds(real_ai, monkeypatch):
    calls = []

    def fake_post(model, body):
        calls.append(model)
        return httpx.Response(429, text="slow down") if len(calls) == 1 else _ok("hello")

    monkeypatch.setattr(real_ai, "_post", fake_post)
    assert real_ai.generate_text("hi") == "hello"
    assert len(calls) == 2 and len(set(calls)) == 1   # retried the SAME model


def test_falls_back_to_second_model_on_404(real_ai, monkeypatch):
    calls = []

    def fake_post(model, body):
        calls.append(model)
        return httpx.Response(404, text="no such model") if len(calls) == 1 else _ok("from fallback")

    monkeypatch.setattr(real_ai, "_post", fake_post)
    assert real_ai.generate_text("hi") == "from fallback"
    assert calls[0] != calls[1]


def test_json_in_code_fence_is_parsed_and_validated(real_ai, monkeypatch):
    monkeypatch.setattr(real_ai, "_post", lambda m, b: _ok('```json\n{"question":"Q?","options":["a","b"]}\n```'))
    out = real_ai.generate_json("make q", Q)
    assert out.question == "Q?" and out.options == ["a", "b"]


def test_bad_json_retries_once_then_raises(real_ai, monkeypatch):
    seen = []

    def fake_post(model, body):
        seen.append(body["contents"][0]["parts"][0]["text"])
        return _ok("not json at all")

    monkeypatch.setattr(real_ai, "_post", fake_post)
    with pytest.raises(AIServiceError):
        real_ai.generate_json("make q", Q)
    assert len(seen) == 2 and "not valid" in seen[1]


def test_schema_mismatch_then_recovers(real_ai, monkeypatch):
    answers = iter([_ok('{"wrong": 1}'), _ok('{"question":"ok","options":["x"]}')])
    monkeypatch.setattr(real_ai, "_post", lambda m, b: next(answers))
    assert real_ai.generate_json("q", Q).question == "ok"


def test_missing_key_blocked_candidates_and_empty_text(real_ai, monkeypatch):
    monkeypatch.setattr(real_ai.settings, "GEMINI_API_KEY", "")
    with pytest.raises(AIServiceError, match="GEMINI_API_KEY"):
        real_ai.generate_text("hi")
    monkeypatch.setattr(real_ai.settings, "GEMINI_API_KEY", "k")

    monkeypatch.setattr(real_ai, "_post", lambda m, b: httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}))
    with pytest.raises(AIServiceError, match="SAFETY"):
        real_ai.generate_text("hi")

    monkeypatch.setattr(real_ai, "_post", lambda m, b: _ok("   "))
    with pytest.raises(AIServiceError, match="empty"):
        real_ai.generate_text("hi")


def test_network_errors_become_ai_service_error(real_ai, monkeypatch):
    def boom(model, body):
        raise httpx.ConnectError("no internet")

    monkeypatch.setattr(real_ai, "_post", boom)
    with pytest.raises(AIServiceError, match="network"):
        real_ai.generate_text("hi")


def test_real_gemini_is_blocked_by_default(monkeypatch):
    """Safety net: without real_ai/_post patching, the conftest guard stops any real HTTP call."""
    from app.services import ai_service

    with pytest.raises(AssertionError, match="never call the real Gemini"):
        ai_service._post("m", {})
