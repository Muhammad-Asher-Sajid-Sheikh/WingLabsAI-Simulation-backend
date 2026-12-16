import re

from app.models.certificate import Certificate
from tests.conftest import all_page_ids, make_user


def finish_course(client, auth):
    for pid in all_page_ids(client):
        assert client.post(f"/api/v1/progress/pages/{pid}/read", headers=auth).status_code == 200


def test_not_eligible_until_every_page_is_read(client, auth, course):
    e = client.get("/api/v1/certificates/eligibility/fake-course", headers=auth).json()
    assert e["eligible"] is False and e["completed_pages"] == 0 and e["total_pages"] == 4
    r = client.post("/api/v1/certificates/fake-course", headers=auth)
    assert r.status_code == 403 and "0/4" in r.json()["detail"]
    client.post(f"/api/v1/progress/pages/{all_page_ids(client)[0]}/read", headers=auth)
    assert client.post("/api/v1/certificates/fake-course", headers=auth).status_code == 403
    assert client.get("/api/v1/certificates", headers=auth).json() == []


def test_issue_verify_and_idempotency(client, auth, course):
    finish_course(client, auth)
    assert client.get("/api/v1/certificates/eligibility/fake-course", headers=auth).json()["eligible"] is True
    r = client.post("/api/v1/certificates/fake-course", headers=auth)
    assert r.status_code == 201
    cert = r.json()
    assert re.fullmatch(r"WL-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}", cert["code"])
    assert cert["recipient_name"] == "Maira Test" and cert["course_title"] == "Fake Course"

    again = client.post("/api/v1/certificates/fake-course", headers=auth).json()
    assert again["code"] == cert["code"]                                   # same certificate, not a new one
    assert len(client.get("/api/v1/certificates", headers=auth).json()) == 1
    e = client.get("/api/v1/certificates/eligibility/fake-course", headers=auth).json()
    assert e["already_issued"] is True and e["certificate_code"] == cert["code"]

    v = client.get(f"/api/v1/certificates/verify/{cert['code']}").json()   # public, no login
    assert v["valid"] is True and v["recipient_name"] == "Maira Test" and v["course_title"] == "Fake Course"
    assert client.get(f"/api/v1/certificates/verify/{cert['code'].lower()}").json()["valid"] is True
    assert client.get("/api/v1/certificates/verify/WL-0000-0000-0000").json()["valid"] is False


def test_certificate_name_is_frozen_at_issue_time(client, auth, course):
    finish_course(client, auth)
    code = client.post("/api/v1/certificates/fake-course", headers=auth).json()["code"]
    client.patch("/api/v1/profile", json={"full_name": "Someone Else"}, headers=auth)
    assert client.get(f"/api/v1/certificates/verify/{code}").json()["recipient_name"] == "Maira Test"


def test_pdf_download(client, auth, auth2, course):
    finish_course(client, auth)
    code = client.post("/api/v1/certificates/fake-course", headers=auth).json()["code"]
    r = client.get(f"/api/v1/certificates/{code}/pdf", headers=auth)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and len(r.content) > 3000
    assert code in r.headers["content-disposition"]
    assert client.get(f"/api/v1/certificates/{code}/pdf", headers=auth2).status_code == 404   # not the owner
    assert client.get(f"/api/v1/certificates/{code}/pdf").status_code == 401
    assert client.get("/api/v1/certificates/WL-FAKE-FAKE-FAKE/pdf", headers=auth).status_code == 404


def test_pdf_survives_unusual_names(client, course, db):
    for i, name in enumerate(["محمد علی Ali", "A" * 90, "Zoë Müller-O'Brien"]):
        h = make_user(client, email=f"n{i}@example.com", name=name)
        finish_course(client, h)
        code = client.post("/api/v1/certificates/fake-course", headers=h).json()["code"]
        r = client.get(f"/api/v1/certificates/{code}/pdf", headers=h)
        assert r.status_code == 200 and r.content.startswith(b"%PDF"), name


def test_one_certificate_per_user_per_course_in_db(client, auth, course, db):
    finish_course(client, auth)
    for _ in range(3):
        client.post("/api/v1/certificates/fake-course", headers=auth)
    assert len(db.query(Certificate).all()) == 1


def test_unknown_course(client, auth):
    assert client.post("/api/v1/certificates/nope", headers=auth).status_code == 404
    assert client.get("/api/v1/certificates/eligibility/nope", headers=auth).status_code == 404
