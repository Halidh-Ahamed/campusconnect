"""GitHub profile summary, fetched by the server and cached (audit F5).

The browser used to call api.github.com directly: 60 requests/hour per IP, so a whole
campus behind one NAT ran out in minutes. Now the server asks once per username per hour
(optional free GITHUB_TOKEN raises the limit to 5,000/h) and every student shares the cache."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections import OrderedDict

from .config import settings

TTL = 3600
MAX_ENTRIES = 1000
_cache: OrderedDict[str, tuple[float, dict | None]] = OrderedDict()


class GitHubUnavailable(Exception):
    pass


def _fetch(username: str) -> list[dict] | None:
    """Raw repo list, or None when the user doesn't exist."""
    req = urllib.request.Request(
        f"https://api.github.com/users/{username}/repos?sort=updated&per_page=30",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "campusconnect",
                 **({"Authorization": f"Bearer {settings.github_token}"} if settings.github_token else {})})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise GitHubUnavailable(f"GitHub answered {e.code}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise GitHubUnavailable("GitHub is unreachable") from e


def summary(username: str) -> dict | None:
    key = username.lower()
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL:
        _cache.move_to_end(key)
        return hit[1]
    repos = _fetch(username)
    data = None
    if repos is not None:
        langs: dict[str, int] = {}
        for r in repos:
            if r.get("language"):
                langs[r["language"]] = langs.get(r["language"], 0) + 1
        data = {"languages": sorted(langs.items(), key=lambda kv: -kv[1])[:6],
                "repos": [{"name": r["name"], "url": r["html_url"], "stars": r.get("stargazers_count", 0),
                           "description": (r.get("description") or "")[:200]}
                          for r in repos if not r.get("fork")][:4]}
    _cache[key] = (time.time(), data)
    while len(_cache) > MAX_ENTRIES:
        _cache.popitem(last=False)
    return data
