"""Public GitHub data for a user, cached so the API doesn't burn rate limits.

Works without a token (60 requests/hour). Set GITHUB_TOKEN for 5,000/hour.
If GitHub is down or rate-limited, the last good response is served (stale)
instead of an error.
"""

from __future__ import annotations

import threading
import time
from collections import Counter
from datetime import date, timedelta

import httpx

API = "https://api.github.com"
TTL_SECONDS = 600

_cache: dict[str, tuple[float, object]] = {}
_lock = threading.Lock()


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def _get(path: str, token: str | None, params: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "personal-api"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = httpx.get(API + path, params=params, headers=headers, timeout=10)
    r.raise_for_status()
    return r.json()


def _cached(key: str, fn):
    with _lock:
        hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL_SECONDS:
        return hit[1]
    try:
        value = fn()
    except httpx.HTTPError:
        if hit:  # serve stale data rather than failing
            return hit[1]
        raise
    with _lock:
        _cache[key] = (time.time(), value)
    return value


def repos(username: str, token: str | None = None) -> list[dict]:
    def load():
        raw = _get(f"/users/{username}/repos", token, {"per_page": 100, "sort": "pushed"})
        return [
            {
                "name": r["name"],
                "description": r["description"],
                "language": r["language"],
                "stars": r["stargazers_count"],
                "forks": r["forks_count"],
                "pushed_at": r["pushed_at"],
                "url": r["html_url"],
                "is_fork": r["fork"],
                "topics": r.get("topics", []),
            }
            for r in raw
        ]

    return _cached(f"repos:{username}", load)


def profile(username: str, token: str | None = None) -> dict:
    def load():
        u = _get(f"/users/{username}", token)
        return {
            "username": u["login"],
            "name": u["name"],
            "bio": u["bio"],
            "avatar_url": u.get("avatar_url"),
            "public_repos": u["public_repos"],
            "followers": u["followers"],
            "following": u["following"],
            "url": u["html_url"],
        }

    return _cached(f"profile:{username}", load)


def summary(username: str, token: str | None = None) -> dict:
    rs = repos(username, token)
    own = [r for r in rs if not r["is_fork"]]
    langs = Counter(r["language"] for r in own if r["language"])
    return {
        **profile(username, token),
        "total_stars": sum(r["stars"] for r in own),
        "languages": dict(langs.most_common()),
        "recent_repos": rs[:6],
    }


def activity(username: str, days: int = 30, token: str | None = None) -> dict:
    """Commits per day from the public events feed (GitHub keeps ~90 days)."""

    def load():
        events = []
        for page in (1, 2, 3):
            batch = _get(f"/users/{username}/events/public", token, {"per_page": 100, "page": page})
            events.extend(batch)
            if len(batch) < 100:
                break
        return events

    events = _cached(f"events:{username}", load)
    per_day: Counter = Counter()
    for e in events:
        if e["type"] == "PushEvent":
            payload = e.get("payload", {})
            per_day[e["created_at"][:10]] += payload.get("size") or 1

    end = date.today()
    labels = [(end - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    return {"days": labels, "commits": [per_day.get(d, 0) for d in labels]}
