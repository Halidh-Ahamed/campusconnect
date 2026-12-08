"""Rules enforced by the API, not the frontend (audit B1, B3, B4, B5, D6)."""
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app import ai, main
from app.routers import teams as teams_router
from test_flow import signup


def _team(c, owner, **kw):
    hk = c.post("/api/hackathons", headers=owner, json={"name": "RulesHack"}).json()["id"]
    body = {"hackathon_id": hk, "name": "Rules", "description": "x" * 20, "required_skills": ["React"], **kw}
    r = c.post("/api/teams", headers=owner, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_patch_is_typed_and_reopen_needs_a_slot(client):
    o = signup(client, "rules1", ["Python"])
    t = _team(client, o)
    url = f"/api/teams/{t['id']}"
    assert client.patch(url, headers=o, json={"owner_id": 999}).status_code == 422      # unknown field
    assert client.patch(url, headers=o, json={"status": "archived"}).status_code == 422  # bad status
    r = client.patch(url, headers=o, json={"status": "open", "slots_open": 0})
    assert r.status_code == 400 and "slot" in r.json()["detail"]
    r = client.patch(url, headers=o, json={"slots_open": 0})                            # last slot removed
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "full"
    r = client.patch(url, headers=o, json={"slots_open": 2})                            # slot added back
    assert r.json()["status"] == "open" and r.json()["slots_open"] == 2
    r = client.patch(url, headers=o, json={"status": "closed"})
    assert r.json()["status"] == "closed"
    assert "TeamPatch" in str(main.app.openapi()["paths"]["/api/teams/{tid}"]["patch"]["requestBody"])


def test_team_skills_are_capped_and_deduped(client):
    o = signup(client, "rules2", ["Python"])
    t = _team(client, o, required_skills=[" React ", "react", "", "x" * 80] + [f"S{i}" for i in range(30)])
    s = t["required_skills"]
    assert len(s) == 15 and s[0] == "React" and s.count("react") == 0 and len(s[1]) == 50


def test_deadline_uses_campus_date(client, monkeypatch):
    o = signup(client, "rules3", ["Python"])
    a = signup(client, "rules3a", ["React"])
    campus = date(2027, 1, 10)
    t = _team(client, o, deadline=str(campus))
    # Server (UTC) still thinks it's the 10th, but at the university it's already the 11th.
    monkeypatch.setattr(teams_router, "campus_today", lambda: campus + timedelta(days=1))
    r = client.post(f"/api/teams/{t['id']}/apply", headers=a, json={})
    assert r.status_code == 400 and "deadline" in r.json()["detail"]
    monkeypatch.setattr(teams_router, "campus_today", lambda: campus)
    assert client.post(f"/api/teams/{t['id']}/apply", headers=a, json={}).status_code == 201


def test_request_id_and_safe_500(client, monkeypatch):
    r = client.get("/api/health")
    assert len(r.headers["X-Request-ID"]) >= 8
    assert client.get("/api/health", headers={"X-Request-ID": "trace-12345678"}).headers["X-Request-ID"] == "trace-12345678"
    assert client.get("/api/health", headers={"X-Request-ID": "bad id<script>"}).headers["X-Request-ID"] != "bad id<script>"

    def boom():
        raise RuntimeError("secret internal detail")
    with TestClient(main.app, raise_server_exceptions=False) as c2:
        monkeypatch.setattr(ai, "ai_status", boom)
        r = c2.get("/api/health")
    assert r.status_code == 500
    body = r.json()
    assert body["request_id"] == r.headers["X-Request-ID"] and "secret" not in r.text
