"""DELETE /me: personal data erased, other people's teams keep working, email reusable."""
from test_flow import signup


def test_delete_account(client):
    c = client
    owner = signup(c, "delowner", ["Python"])
    me = signup(c, "leaver", ["React"], ["health"], contact="@leaver_ig")
    me_id = c.get("/api/me", headers=me).json()["id"]
    hk = c.post("/api/hackathons", headers=owner, json={"name": "DelHack"}).json()["id"]
    t = c.post("/api/teams", headers=owner, json={"hackathon_id": hk, "name": "Keep", "description": "x" * 20,
                                                  "required_skills": ["React"], "slots_open": 1}).json()
    a = c.post(f"/api/teams/{t['id']}/apply", headers=me, json={}).json()
    c.post(f"/api/applications/{a['id']}/accept", headers=owner)
    assert c.get(f"/api/teams/{t['id']}", headers=owner).json()["status"] == "full"
    mine = c.post("/api/teams", headers=me, json={"hackathon_id": hk, "name": "Mine", "description": "y" * 20,
                                                  "required_skills": ["Go"]}).json()

    assert c.request("DELETE", "/api/me", headers=me, json={"password": "wrong-pass"}).status_code == 403
    assert c.request("DELETE", "/api/me", headers=me, json={"password": "password123"}).status_code == 204

    assert c.get("/api/me", headers=me).status_code == 401                     # old token is dead
    assert c.post("/api/auth/login", json={"email": "leaver@demo.edu", "password": "password123"}).status_code == 401
    pub = c.get(f"/api/users/{me_id}", headers=owner).json()
    assert pub["name"] == "Deleted user" and pub["skills"] == [] and pub["bio"] == ""
    d = c.get(f"/api/teams/{t['id']}", headers=owner).json()
    assert d["status"] == "open" and d["slots_open"] == 1 and d["member_count"] == 1   # slot freed
    assert c.get(f"/api/teams/{mine['id']}", headers=owner).json()["status"] == "closed"
    # The email can be used again
    signup(c, "leaver", ["React"])


def test_github_summary_is_cached_server_side(client, monkeypatch):
    from app import github
    calls = []

    def fake(username):
        calls.append(username)
        if username == "ghost":
            return None
        return [{"name": "a", "html_url": "u", "language": "Python", "fork": False},
                {"name": "b", "html_url": "u", "language": "Python", "fork": True},
                {"name": "c", "html_url": "u", "language": "Go", "fork": False}]
    monkeypatch.setattr(github, "_fetch", fake)
    github._cache.clear()
    h = signup(client, "ghuser", ["Python"])
    r = client.get("/api/github?username=Octo", headers=h).json()
    assert r["languages"][0] == ["Python", 2] and [x["name"] for x in r["repos"]] == ["a", "c"]
    client.get("/api/github?username=octo", headers=h)
    assert calls == ["Octo"]                                    # second call served from cache
    assert client.get("/api/github?username=ghost", headers=h).status_code == 404
    assert client.get("/api/github?username=bad/../x", headers=h).status_code == 422

    def down(username):
        raise github.GitHubUnavailable("x")
    monkeypatch.setattr(github, "_fetch", down)
    assert client.get("/api/github?username=newname", headers=h).status_code == 503
