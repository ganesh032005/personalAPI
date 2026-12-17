import httpx
import pytest

from app.services import github

PROFILE = {
    "login": "ganesh032005",
    "name": "Ganesh",
    "bio": None,
    "avatar_url": "https://a/b.png",
    "public_repos": 2,
    "followers": 3,
    "following": 4,
    "html_url": "https://github.com/ganesh032005",
}
REPOS = [
    {
        "name": "personalAPI",
        "description": "This site",
        "language": "Python",
        "stargazers_count": 5,
        "forks_count": 1,
        "pushed_at": "2026-12-01T00:00:00Z",
        "html_url": "https://github.com/x/1",
        "fork": False,
    },
    {
        "name": "forked",
        "description": None,
        "language": "Java",
        "stargazers_count": 100,
        "forks_count": 0,
        "pushed_at": "2026-11-01T00:00:00Z",
        "html_url": "https://github.com/x/2",
        "fork": True,
    },
]


@pytest.fixture
def fake_github(monkeypatch):
    calls = []

    def fake_get(path, token, params=None):
        calls.append(path)
        if path.endswith("/repos"):
            return REPOS
        if "/events/public" in path:
            from datetime import date

            today = date.today().isoformat()
            return [
                {"type": "PushEvent", "created_at": f"{today}T10:00:00Z", "payload": {"size": 3}},
                {"type": "WatchEvent", "created_at": f"{today}T11:00:00Z", "payload": {}},
            ]
        return PROFILE

    monkeypatch.setattr(github, "_get", fake_get)
    return calls


def test_summary(client, fake_github):
    body = client.get("/api/github").json()
    assert body["username"] == "ganesh032005"
    assert body["languages"] == {"Python": 1}  # forks are excluded
    assert body["total_stars"] == 5
    assert len(body["recent_repos"]) == 2


def test_responses_are_cached(client, fake_github):
    client.get("/api/github")
    client.get("/api/github")
    assert fake_github.count("/users/ganesh032005") == 1


def test_activity(client, fake_github):
    body = client.get("/api/github/activity", params={"days": 7}).json()
    assert len(body["days"]) == 7
    assert body["commits"][-1] == 3
    assert client.get("/api/github/activity", params={"days": 500}).status_code == 422


def _status_error(code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://api.github.com/x")
    return httpx.HTTPStatusError("boom", request=request, response=httpx.Response(code, request=request))


@pytest.mark.parametrize(("code", "expected"), [(403, 503), (429, 503), (404, 404), (500, 502)])
def test_errors_are_mapped(client, monkeypatch, code, expected):
    def fail(*args, **kwargs):
        raise _status_error(code)

    monkeypatch.setattr(github, "_get", fail)
    assert client.get("/api/github/repos").status_code == expected


def test_stale_data_served_when_github_fails(client, fake_github, monkeypatch):
    assert client.get("/api/github/repos").status_code == 200
    monkeypatch.setattr(github, "TTL_SECONDS", -1)  # everything is now expired

    def fail(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(github, "_get", fail)
    r = client.get("/api/github/repos")
    assert r.status_code == 200
    assert r.json()[0]["name"] == "personalAPI"


def test_username_override(make_client, fake_github):
    client = make_client(github_username="someone-else")
    client.get("/api/github/repos")
    assert "/users/someone-else/repos" in fake_github
