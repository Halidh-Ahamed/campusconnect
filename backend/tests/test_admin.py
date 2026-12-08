"""Campus moderation: reports reach a moderator who can hide teams and suspend users."""
import pytest

from app.config import settings
from test_flow import signup


@pytest.fixture
def mod(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_emails", "modm@demo.edu, other@x.edu")
    r = client.post("/api/auth/login", json={"email": "modm@demo.edu", "password": "password123"})
    if r.status_code == 200:
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return signup(client, "modm", ["Python"])


def test_non_admin_is_refused(client):
    u = signup(client, "plainu", ["React"])
    assert client.get("/api/admin/reports", headers=u).status_code == 403
    assert client.get("/api/me", headers=u).json()["is_admin"] is False


def test_report_hide_team_and_suspend_user(client, mod):
    assert client.get("/api/me", headers=mod).json()["is_admin"] is True
    owner = signup(client, "spammer", ["Python"])
    victim = signup(client, "victim", ["React"])
    owner_id = client.get("/api/me", headers=owner).json()["id"]
    hk = client.post("/api/hackathons", headers=owner, json={"name": "ModHack"}).json()["id"]
    t = client.post("/api/teams", headers=owner, json={"hackathon_id": hk, "name": "Spam team", "description": "buy followers now",
                                                       "required_skills": ["React"]}).json()
    r_team = client.post("/api/reports", headers=victim, json={"target_team_id": t["id"], "reason": "spam team"}).json()
    r_user = client.post("/api/reports", headers=victim, json={"target_user_id": owner_id, "reason": "spammer"}).json()

    reports = client.get("/api/admin/reports", headers=mod)
    ids = {r["id"] for r in reports.json()}
    assert {r_team["id"], r_user["id"]} <= ids and int(reports.headers["X-Total-Count"]) >= 2

    # wrong action for the report type
    assert client.post(f"/api/admin/reports/{r_team['id']}/resolve", headers=mod,
                       json={"action": "suspend_user"}).status_code == 400
    # hide the team: gone for everyone except its members
    assert client.post(f"/api/admin/reports/{r_team['id']}/resolve", headers=mod,
                       json={"action": "hide_team", "note": "spam"}).status_code == 200
    assert client.get(f"/api/teams/{t['id']}", headers=victim).status_code == 404
    assert all(x["id"] != t["id"] for x in client.get("/api/teams?only_open=false", headers=victim).json())
    assert client.get(f"/api/teams/{t['id']}", headers=owner).status_code == 200
    # can't resolve twice
    assert client.post(f"/api/admin/reports/{r_team['id']}/resolve", headers=mod,
                       json={"action": "dismiss"}).status_code == 400

    # suspend the user: existing token stops working, login refused
    assert client.post(f"/api/admin/reports/{r_user['id']}/resolve", headers=mod,
                       json={"action": "suspend_user"}).status_code == 200
    assert client.get("/api/me", headers=owner).status_code == 403
    r = client.post("/api/auth/login", json={"email": "spammer@demo.edu", "password": "password123"})
    assert r.status_code == 403 and "suspended" in r.json()["detail"]

    # both are reversible
    assert client.post(f"/api/admin/users/{owner_id}/unsuspend", headers=mod).status_code == 200
    assert client.get("/api/me", headers=owner).status_code == 200
    assert client.post(f"/api/admin/teams/{t['id']}/unhide", headers=mod).status_code == 200
    assert client.get(f"/api/teams/{t['id']}", headers=victim).status_code == 200

    resolved = client.get("/api/admin/reports?status=resolved", headers=mod).json()
    assert {r["resolution"] for r in resolved if r["id"] in (r_team["id"], r_user["id"])} == {"hide_team", "suspend_user"}


def test_moderators_cannot_be_suspended(client, mod):
    reporter = signup(client, "rep2", ["React"])
    mod_id = client.get("/api/me", headers=mod).json()["id"]
    r = client.post("/api/reports", headers=reporter, json={"target_user_id": mod_id, "reason": "abuse"}).json()
    assert client.post(f"/api/admin/reports/{r['id']}/resolve", headers=mod,
                       json={"action": "suspend_user"}).status_code == 400
