import pytest

PROTECTED = [
    ("get", "/api/v1/profile"),
    ("patch", "/api/v1/profile"),
    ("post", "/api/v1/progress/pages/1/read"),
    ("get", "/api/v1/progress/summary"),
    ("get", "/api/v1/progress/activity"),
    ("post", "/api/v1/quiz/start"),
    ("post", "/api/v1/quiz/1/submit"),
    ("get", "/api/v1/quiz/history"),
    ("post", "/api/v1/ai/analogy"),
    ("post", "/api/v1/ai/example"),
    ("post", "/api/v1/ai/quiz-from-text"),
    ("post", "/api/v1/ai/ask"),
    ("get", "/api/v1/certificates"),
    ("post", "/api/v1/certificates/some-course"),
    ("get", "/api/v1/certificates/WL-AAAA-BBBB-CCCC/pdf"),
    ("get", "/api/v1/projects"),
    ("post", "/api/v1/projects/1/submit"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_endpoint_requires_login(client, method, path):
    r = client.request(method.upper(), path, json={} if method in ("post", "patch") else None)
    assert r.status_code == 401, f"{method.upper()} {path} returned {r.status_code}"


@pytest.mark.parametrize("path", ["/health", "/api/v1/courses", "/api/v1/progress/leaderboard", "/api/v1/certificates/verify/WL-AAAA-BBBB-CCCC"])
def test_public_endpoints(client, path):
    assert client.get(path).status_code == 200


def test_openapi_lists_every_feature(client):
    paths = client.get("/openapi.json").json()["paths"]
    for needed in ["/api/v1/quiz/start", "/api/v1/ai/analogy", "/api/v1/ai/example", "/api/v1/ai/quiz-from-text",
                   "/api/v1/progress/pages/{page_id}/read", "/api/v1/certificates/{code}/pdf", "/api/v1/projects/{project_id}/submit"]:
        assert needed in paths
