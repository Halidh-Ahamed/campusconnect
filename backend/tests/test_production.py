"""Production-only behaviour: security headers, API docs disabled, unsafe links rejected."""
from fastapi.testclient import TestClient

from app import main
from app.config import settings


def test_security_headers_present(client):
    r = client.get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" not in r.headers  # dev: no HSTS on plain http


def test_docs_disabled_and_hsts_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    prod_app = main.create_app()
    c = TestClient(prod_app)  # no context manager: skip startup/migrations
    assert c.get("/docs").status_code == 404
    assert c.get("/openapi.json").status_code == 404
    assert "max-age" in c.get("/api/health").headers["Strict-Transport-Security"]


def test_dev_has_docs(client):
    assert client.get("/docs").status_code == 200


def test_hackathon_url_must_be_http(client):
    from conftest import last_code
    client.post("/api/auth/register", json={"email": "url@demo.edu", "password": "password123", "name": "u"})
    tok = client.post("/api/auth/verify", json={"email": "url@demo.edu", "code": last_code("url@demo.edu")}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    for bad in ("javascript:alert(1)", "data:text/html,hi", "ftp://x"):
        assert client.post("/api/hackathons", headers=h, json={"name": "h", "url": bad}).status_code == 422
    assert client.post("/api/hackathons", headers=h, json={"name": "h", "url": "https://devfolio.co"}).status_code == 201
