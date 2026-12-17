NEW_PROJECT = {
    "name": "Weather Bot",
    "summary": "Tells you the weather.",
    "body": "## Details\nIt works.",
    "tags": ["Python", "python", " APIs "],
    "repo_url": "https://github.com/example/weather",
    "featured": True,
}


def test_projects_are_seeded(client):
    projects = client.get("/api/projects").json()
    assert projects[0]["slug"] == "personal-api-platform"
    assert {p["name"] for p in projects} >= {"RAG Chatbot", "Safe Campus"}
    featured = client.get("/api/projects", params={"featured": True}).json()
    assert all(p["featured"] for p in featured)
    tagged = client.get("/api/projects", params={"tag": "langgraph"}).json()
    assert [p["name"] for p in tagged] == ["Multi-Agent Research Assistant"]


def test_project_lookup_by_slug_or_name(client):
    assert client.get("/api/projects/rag-chatbot").json()["name"] == "RAG Chatbot"
    assert client.get("/api/projects/RAG Chatbot").json()["slug"] == "rag-chatbot"
    assert client.get("/api/projects/nope").status_code == 404


def test_project_writes_need_auth(client):
    assert client.post("/api/projects", json=NEW_PROJECT).status_code == 401
    bad = {"Authorization": "Bearer not-a-token"}
    assert client.post("/api/projects", json=NEW_PROJECT, headers=bad).status_code == 401


def test_project_crud(client, auth_headers):
    r = client.post("/api/projects", json=NEW_PROJECT, headers=auth_headers)
    assert r.status_code == 201, r.text
    created = r.json()
    assert created["slug"] == "weather-bot"
    assert created["tags"] == ["Python", "APIs"]  # trimmed and de-duplicated

    assert client.post("/api/projects", json=NEW_PROJECT, headers=auth_headers).status_code == 409

    updated = {**NEW_PROJECT, "summary": "Now with forecasts.", "slug": "weather-bot-2"}
    r = client.put("/api/projects/weather-bot", json=updated, headers=auth_headers)
    assert r.json()["summary"] == "Now with forecasts."
    assert client.get("/api/projects/weather-bot-2").status_code == 200

    assert client.delete("/api/projects/weather-bot-2", headers=auth_headers).status_code == 204
    assert client.get("/api/projects/weather-bot-2").status_code == 404


def test_project_validation(client, key_headers):
    r = client.post(
        "/api/projects", json={**NEW_PROJECT, "repo_url": "javascript:alert(1)"}, headers=key_headers
    )
    assert r.status_code == 422
    r = client.post("/api/projects", json={**NEW_PROJECT, "slug": "Bad Slug"}, headers=key_headers)
    assert r.status_code == 422


def test_seeded_post(client):
    posts = client.get("/api/posts").json()
    assert [p["slug"] for p in posts] == ["how-this-site-works"]
    assert "body" not in posts[0]
    post = client.get("/api/posts/how-this-site-works").json()
    assert post["reading_minutes"] >= 2
    assert "## Ask my AI" in post["body"]


def test_drafts_are_private(client, auth_headers):
    draft = {"title": "Secret draft", "body": "Work in progress", "tags": ["notes"]}
    r = client.post("/api/posts", json=draft, headers=auth_headers)
    assert r.status_code == 201
    assert r.json()["published_at"] is None

    assert client.get("/api/posts/secret-draft").status_code == 404
    assert client.get("/api/posts/secret-draft", headers=auth_headers).status_code == 200
    assert len(client.get("/api/posts", params={"include_drafts": True}).json()) == 1
    assert len(client.get("/api/posts", params={"include_drafts": True}, headers=auth_headers).json()) == 2

    r = client.put("/api/posts/secret-draft", json={**draft, "published": True}, headers=auth_headers)
    assert r.json()["published_at"] is not None
    assert client.get("/api/posts/secret-draft").status_code == 200
    assert client.get("/api/posts", params={"tag": "NOTES"}).json()[0]["slug"] == "secret-draft"

    assert client.delete("/api/posts/secret-draft", headers=auth_headers).status_code == 204
