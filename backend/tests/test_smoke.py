def test_health_and_root_redirect(client):
    assert client.get("/health").json()["status"] == "ok"
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/docs"
    assert client.get("/docs").status_code == 200
