"""
Tenant isolation: a user must never read or act on another university's data.
Every route with an id in its path (or an id in its body) is called with an id from university B
by a user of university A, and must answer 404. `test_every_id_route_is_covered` fails when a new
route is added without an isolation case here.
"""
import pytest

from app.db import SessionLocal
from app.main import app
from app.models import University
from conftest import last_code

IDS = {}


def signup(c, email, skills=("React",)):
    c.post("/api/auth/register", json={"email": email, "password": "password123", "name": email.split("@")[0]})
    tok = c.post("/api/auth/verify", json={"email": email, "code": last_code(email)}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    c.put("/api/me", headers=h, json={"skills": list(skills), "contact_handle": "@" + email})
    return h


@pytest.fixture(scope="module")
def world(client):
    with SessionLocal() as db:
        db.add(University(name="Other Uni", email_domain="other.edu"))
        db.commit()
    a = signup(client, "alice@demo.edu")
    b_owner = signup(client, "bob@other.edu")
    b_member = signup(client, "carol@other.edu")
    hk = client.post("/api/hackathons", headers=b_owner, json={"name": "B hack"}).json()
    team = client.post("/api/teams", headers=b_owner, json={"hackathon_id": hk["id"], "name": "B team",
                                                            "required_skills": ["React"]}).json()
    app_ = client.post(f"/api/teams/{team['id']}/apply", headers=b_member, json={}).json()
    rep = client.post("/api/reports", headers=b_member, json={"target_team_id": team["id"], "reason": "B report"}).json()
    IDS.update(user=client.get("/api/me", headers=b_owner).json()["id"], hackathon=hk["id"], team=team["id"],
               application=app_["id"], report=rep["id"])
    # Alice is a moderator at A: admin routes must still never reach B's data.
    from app.config import settings
    old = settings.admin_emails
    settings.admin_emails = "alice@demo.edu"
    yield {"a": a}
    settings.admin_emails = old


CASES = [
    ("GET", "/api/users/{user}", None),
    ("GET", "/api/hackathons/{hackathon}", None),
    ("GET", "/api/teams/{team}", None),
    ("PATCH", "/api/teams/{team}", {"name": "pwned"}),
    ("POST", "/api/teams/{team}/apply", {}),
    ("GET", "/api/teams/{team}/applications", None),
    ("GET", "/api/teams/{team}/suggestions", None),
    ("POST", "/api/applications/{application}/accept", None),
    ("POST", "/api/applications/{application}/reject", None),
    ("POST", "/api/applications/{application}/withdraw", None),
    ("POST", "/api/blocks/{user}", None),
    ("DELETE", "/api/blocks/{user}", None),
    ("POST", "/api/reports", {"target_user_id": "{user}", "reason": "spam spam"}),
    ("POST", "/api/reports", {"target_team_id": "{team}", "reason": "spam spam"}),
    ("POST", "/api/teams", {"hackathon_id": "{hackathon}", "name": "x"}),
    ("POST", "/api/admin/reports/{report}/resolve", {"action": "dismiss"}),
    ("POST", "/api/admin/users/{user}/unsuspend", None),
    ("POST", "/api/admin/teams/{team}/unhide", None),
]


def _fill(v):
    if isinstance(v, str) and v.startswith("{"):
        return IDS[v.strip("{}")]
    return v


@pytest.mark.parametrize("method,path,body", CASES, ids=[f"{m} {p} {sorted(b) if b else ''}" for m, p, b in CASES])
def test_cross_university_access_is_404(client, world, method, path, body):
    url = path.format(**IDS)
    json = {k: _fill(v) for k, v in body.items()} if body is not None else None
    r = client.request(method, url, headers=world["a"], json=json)
    assert r.status_code == 404, f"{method} {url} -> {r.status_code} {r.text}"


def test_lists_do_not_include_other_university(client, world):
    assert client.get("/api/teams?only_open=false", headers=world["a"]).json() == []
    assert client.get("/api/hackathons", headers=world["a"]).json() == []
    assert client.get("/api/admin/reports?status=all", headers=world["a"]).json() == []


def test_same_university_report_and_block_still_work(client, world):
    h = signup(client, "dave@demo.edu")
    alice_id = client.get("/api/me", headers=world["a"]).json()["id"]
    assert client.post("/api/reports", headers=h, json={"target_user_id": alice_id, "reason": "test report"}).status_code == 201
    assert client.post(f"/api/blocks/{alice_id}", headers=h).status_code == 201
    assert client.delete(f"/api/blocks/{alice_id}", headers=h).status_code == 200


def test_every_id_route_is_covered():
    import re
    norm = lambda path: re.sub(r"\{[^}]+\}", "{}", path)
    id_routes = {(m.upper(), norm(path)) for path, ops in app.openapi()["paths"].items() if "{" in path
                 for m in ops}
    assert id_routes, "route discovery found nothing; the safety net would be vacuous"
    covered = {(m, norm(p)) for m, p, _ in CASES}
    missing = id_routes - covered
    assert not missing, f"Add isolation cases for: {sorted(missing)}"
