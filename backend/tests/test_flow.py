"""End-to-end API flow tests (fixtures in conftest.py)."""
from conftest import last_code


def signup(c, name, skills, interests=(), contact=None):
    r = c.post("/api/auth/register", json={"email": f"{name}@demo.edu", "password": "password123", "name": name})
    assert r.status_code == 200, r.text
    assert "dev_code" not in r.json() and "code" not in r.json()  # never returned by the API
    tok = c.post("/api/auth/verify", json={"email": f"{name}@demo.edu", "code": last_code(f"{name}@demo.edu")}).json()["access_token"]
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
    client.post("/api/auth/register", json={"email": "nv@demo.edu", "password": "password123", "name": "nv"})
    r = client.post("/api/auth/login", json={"email": "nv@demo.edu", "password": "password123"})
    assert r.status_code == 403  # no token until the email is verified
    # Even with a valid token (e.g. issued before a future bug), verified-only routes stay closed
    from app.db import SessionLocal
    from app.models import User
    from app.security import create_token
    with SessionLocal() as db:
        uid = db.query(User).filter(User.email == "nv@demo.edu").one().id
    assert client.get("/api/teams", headers={"Authorization": f"Bearer {create_token(uid)}"}).status_code == 403
