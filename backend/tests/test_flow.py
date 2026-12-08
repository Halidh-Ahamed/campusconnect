import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["AI_MODE"] = os.getenv("AI_MODE", "tfidf")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


def signup(c, name, skills, interests=(), contact=None):
    r = c.post("/api/auth/register", json={"email": f"{name}@demo.edu", "password": "password123", "name": name})
    assert r.status_code == 200, r.text
    tok = c.post("/api/auth/verify", json={"email": f"{name}@demo.edu", "code": r.json()["dev_code"]}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    c.put("/api/me", headers=h, json={"skills": list(skills), "interests": list(interests),
                                      "contact_handle": contact or f"@{name}", "bio": f"{name} bio"})
    return h


def test_full_flow(client):
    c = client
    assert c.post("/api/auth/register", json={"email": "x@gmail.com", "password": "password123", "name": "x"}).status_code == 400

    owner = signup(c, "owner", ["Python", "NLP"])
    good = signup(c, "good", ["React", "fastapi", "ui"], ["healthcare"])
    weak = signup(c, "weak", ["Blockchain"])

    hk = c.post("/api/hackathons", headers=owner, json={"name": "Hack"}).json()
    cls = c.post("/api/ai/classify", headers=owner, json={"text": "A chatbot that helps patients understand prescriptions"}).json()
    assert cls["domain"] and cls["suggested_skills"]

    team = c.post("/api/teams", headers=owner, json={
        "hackathon_id": hk["id"], "name": "MediBot", "description": "NLP chatbot for patients and doctors",
        "required_skills": ["React", "FastAPI", "UI/UX Design"], "slots_open": 1}).json()
    assert team["domain"]  # auto-filled by classifier

    browse = c.get("/api/teams", headers=good).json()
    assert browse[0]["match"]["total"] > 0

    a1 = c.post(f"/api/teams/{team['id']}/apply", headers=good, json={"message": "hi"}).json()
    c.post(f"/api/teams/{team['id']}/apply", headers=weak, json={})
    assert c.post(f"/api/teams/{team['id']}/apply", headers=good, json={}).status_code == 409

    apps = c.get(f"/api/teams/{team['id']}/applications", headers=owner).json()
    assert apps[0]["user"]["name"] == "good"  # ranked first
    assert apps[0]["score"]["matched_skills"] == ["fastapi", "react", "ui/ux design"]
    assert apps[0]["score"]["components"]["skill_coverage"] == 1.0  # owner already has the rest
    assert apps[0]["contact_handle"] is None  # hidden before accept

    # Contacts hidden before acceptance
    d = c.get(f"/api/teams/{team['id']}", headers=good).json()
    assert all(m["contact_handle"] is None for m in d["members"])

    assert c.post(f"/api/applications/{a1['id']}/accept", headers=good).status_code == 403
    acc = c.post(f"/api/applications/{a1['id']}/accept", headers=owner).json()
    assert acc["status"] == "accepted" and acc["contact_handle"] == "@good"

    d = c.get(f"/api/teams/{team['id']}", headers=good).json()
    assert {m["contact_handle"] for m in d["members"]} == {"@owner", "@good"}
    assert d["status"] == "full"
    mine = c.get("/api/me/applications", headers=good).json()
    assert mine[0]["contact_handle"] == "@owner"

    # Team full -> no more applications
    late = signup(c, "late", ["React"])
    assert c.post(f"/api/teams/{team['id']}/apply", headers=late, json={}).status_code == 400

    # Block hides the team owner's teams
    me_owner = c.get("/api/me", headers=owner).json()
    c.post(f"/api/blocks/{me_owner['id']}", headers=late)
    assert c.get("/api/teams?only_open=false", headers=late).json() == []
    assert c.post("/api/reports", headers=late, json={"target_team_id": team["id"], "reason": "spam team"}).status_code == 201

    sugg = c.get(f"/api/teams/{team['id']}/suggestions", headers=owner).json()
    assert all("contact_handle" not in s["user"] for s in sugg)


def test_unverified_blocked(client):
    r = client.post("/api/auth/register", json={"email": "nv@demo.edu", "password": "password123", "name": "nv"})
    tok = client.post("/api/auth/login", json={"email": "nv@demo.edu", "password": "password123"}).json()["access_token"]
    assert client.get("/api/teams", headers={"Authorization": f"Bearer {tok}"}).status_code == 403


def test_owner_can_edit_team(client):
    h = signup(client, "editor", ["Python"])
    hk = client.post("/api/hackathons", headers=h, json={"name": "H2"}).json()
    t = client.post("/api/teams", headers=h, json={"hackathon_id": hk["id"], "name": "T", "required_skills": ["SQL"]}).json()
    r = client.patch(f"/api/teams/{t['id']}", headers=h, json={"slots_open": 3, "status": "closed", "name": "T2"})
    assert r.status_code == 200 and r.json()["slots_open"] == 3 and r.json()["status"] == "closed" and r.json()["name"] == "T2"
    other = signup(client, "intruder", ["SQL"])
    assert client.patch(f"/api/teams/{t['id']}", headers=other, json={"name": "x"}).status_code == 403
