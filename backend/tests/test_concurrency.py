"""Accept race (audit S10) and DB invariants (D5)."""
import threading

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal, engine
from app.models import Team
from app.routers.teams import claim_slot
from conftest import PG_URL
from test_flow import signup


def _team_with_two_applicants(c, tag):
    owner = signup(c, f"{tag}o", ["Python"])
    a = signup(c, f"{tag}a", ["React"])
    b = signup(c, f"{tag}b", ["React"])
    hk = c.post("/api/hackathons", headers=owner, json={"name": f"{tag} hack"}).json()["id"]
    t = c.post("/api/teams", headers=owner, json={"hackathon_id": hk, "name": tag, "description": "x" * 20,
                                                  "required_skills": ["React"], "slots_open": 1}).json()
    aa = c.post(f"/api/teams/{t['id']}/apply", headers=a, json={}).json()
    ab = c.post(f"/api/teams/{t['id']}/apply", headers=b, json={}).json()
    return owner, t, aa, ab


def test_last_slot_cannot_be_given_twice_via_api(client):
    owner, t, aa, ab = _team_with_two_applicants(client, "race1")
    assert client.post(f"/api/applications/{aa['id']}/accept", headers=owner).status_code == 200
    r = client.post(f"/api/applications/{ab['id']}/accept", headers=owner)
    assert r.status_code == 409 and "slots" in r.json()["detail"]
    d = client.get(f"/api/teams/{t['id']}", headers=owner).json()
    assert d["slots_open"] == 0 and d["status"] == "full" and d["member_count"] == 2
    # B's application is still pending (nothing half-applied)
    apps = {x["id"]: x["status"] for x in client.get(f"/api/teams/{t['id']}/applications", headers=owner).json()}
    assert apps[ab["id"]] == "pending"


def test_stale_reader_loses(client):
    """Two requests both READ slots_open = 1; only the first conditional UPDATE wins."""
    _, t, _, _ = _team_with_two_applicants(client, "race2")
    s1, s2 = SessionLocal(), SessionLocal()
    try:
        assert s1.get(Team, t["id"]).slots_open == 1 and s2.get(Team, t["id"]).slots_open == 1
        assert claim_slot(s1, t["id"]) is True
        s1.commit()
        assert claim_slot(s2, t["id"]) is False
        s2.rollback()
    finally:
        s1.close(), s2.close()


@pytest.mark.skipif(not PG_URL, reason="real row locking needs Postgres (set TEST_DATABASE_URL)")
def test_concurrent_claims_on_postgres(client):
    """The second transaction blocks on the row lock, then re-checks slots_open > 0 and loses."""
    _, t, _, _ = _team_with_two_applicants(client, "race3")
    s1, s2 = SessionLocal(), SessionLocal()
    result = {}
    try:
        assert claim_slot(s1, t["id"]) is True              # holds the row lock, not committed
        th = threading.Thread(target=lambda: result.setdefault("s2", claim_slot(s2, t["id"])))
        th.start()
        th.join(0.5)
        assert th.is_alive(), "second claim should be waiting for the lock"
        s1.commit()
        th.join(5)
        assert result["s2"] is False
        s2.rollback()
    finally:
        s1.close(), s2.close()


def test_db_rejects_negative_slots_and_bad_status(client):
    _, t, _, _ = _team_with_two_applicants(client, "race4")
    for sql in (f"UPDATE teams SET slots_open = -1 WHERE id = {t['id']}",
                f"UPDATE teams SET status = 'weird' WHERE id = {t['id']}",
                f"UPDATE applications SET status = 'maybe' WHERE team_id = {t['id']}"):
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(text(sql))
