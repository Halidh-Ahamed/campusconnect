"""Pagination (audit D7): limit/offset, X-Total-Count, and pages that don't overlap."""
from test_flow import signup


def test_team_pages(client):
    c = client
    u = signup(c, "pager", ["React"])
    hk = c.post("/api/hackathons", headers=u, json={"name": "PageHack"}).json()["id"]
    for i in range(7):
        c.post("/api/teams", headers=u, json={"hackathon_id": hk, "name": f"P{i}", "description": "x" * 20,
                                              "required_skills": ["React"], "domain": "Education", "tech_category": "Web App"})
    for sort in ("match", "new", "deadline"):
        seen = []
        for off in (0, 3, 6):
            r = c.get(f"/api/teams?hackathon_id={hk}&only_open=false&sort={sort}&limit=3&offset={off}", headers=u)
            assert r.status_code == 200 and r.headers["X-Total-Count"] == "7"
            seen += [t["id"] for t in r.json()]
        assert len(seen) == 7 and len(set(seen)) == 7, sort       # every team exactly once


def test_limits_are_bounded(client):
    u = signup(client, "pager2", ["React"])
    assert client.get("/api/teams?limit=101", headers=u).status_code == 422
    assert client.get("/api/teams?offset=-1", headers=u).status_code == 422
    r = client.get("/api/hackathons?limit=1", headers=u)
    assert r.status_code == 200 and len(r.json()) <= 1 and int(r.headers["X-Total-Count"]) >= 1
    r = client.get("/api/me/applications", headers=u)
    assert r.headers["X-Total-Count"] == "0"
