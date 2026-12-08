"""Query-count guard for the list endpoints (audit D2: 151 teams used to cost 307 queries).

The number of SQL statements per request must not grow with the number of teams."""
from contextlib import contextmanager

from sqlalchemy import event

from app.db import engine
from test_flow import signup


@contextmanager
def count_queries():
    n = [0]

    def inc(*_):
        n[0] += 1
    event.listen(engine, "before_cursor_execute", inc)
    try:
        yield n
    finally:
        event.remove(engine, "before_cursor_execute", inc)


def _make_teams(c, owner, hk, k, start=0):
    for i in range(start, start + k):
        r = c.post("/api/teams", headers=owner, json={
            "hackathon_id": hk, "name": f"Team {i}", "description": "A web app for campus events",
            "required_skills": ["React", "FastAPI"], "domain": "Education", "tech_category": "Web App"})
        assert r.status_code == 201, r.text


def test_list_queries_do_not_grow_with_teams(client):
    c = client
    owner = signup(c, "qowner", ["Python"])
    viewer = signup(c, "qviewer", ["React"])
    hk = c.post("/api/hackathons", headers=owner, json={"name": "QHack"}).json()["id"]

    _make_teams(c, owner, hk, 3)
    t0 = c.get("/api/teams", headers=viewer).json()
    c.post(f"/api/teams/{t0[0]['id']}/apply", headers=viewer, json={})
    with count_queries() as small:
        assert len(c.get("/api/teams?limit=100", headers=viewer).json()) == 3
    with count_queries() as mine_small:
        c.get("/api/me/teams", headers=owner)

    _make_teams(c, owner, hk, 20, start=3)
    with count_queries() as big:
        out = c.get("/api/teams?limit=100", headers=viewer).json()
    with count_queries() as mine_big:
        c.get("/api/me/teams", headers=owner)

    assert len(out) == 23
    assert any(t["my_status"] == "pending" for t in out)      # batched status lookup still works
    assert all(t["hackathon_name"] == "QHack" for t in out)
    assert big[0] == small[0], (small[0], big[0])
    assert mine_big[0] == mine_small[0], (mine_small[0], mine_big[0])


def test_hackathon_list_queries_do_not_grow(client):
    c = client
    u = signup(c, "hkq", ["Python"])
    c.post("/api/hackathons", headers=u, json={"name": "H0"})
    with count_queries() as small:
        n0 = len(c.get("/api/hackathons", headers=u).json())
    for i in range(10):
        h = c.post("/api/hackathons", headers=u, json={"name": f"H{i + 1}"}).json()
        c.post("/api/teams", headers=u, json={"hackathon_id": h["id"], "name": "T", "description": "x" * 20,
                                              "required_skills": ["React"], "domain": "Education", "tech_category": "Web App"})
    with count_queries() as big:
        out = c.get("/api/hackathons", headers=u).json()
    assert len(out) == n0 + 10 and sum(h["team_count"] for h in out) >= 10
    assert big[0] == small[0]
