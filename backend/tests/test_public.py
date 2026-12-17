import json


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["assistant"] == "retrieval"
    assert body["admin_enabled"] is True


def test_index_lists_endpoints(client):
    body = client.get("/api").json()
    assert body["message"].startswith("Hi, I'm Ganesh")
    assert "/api/projects" in body["endpoints"]["content"]


def test_profile_endpoints(client):
    assert client.get("/api/about").json()["name"] == "Ganesh"
    assert "Python" in client.get("/api/skills").json()["languages"]
    assert client.get("/api/links").json()["github"].endswith("ganesh032005")
    # TODO placeholders are hidden from visitors
    assert client.get("/api/interests").json() == []
    assert client.get("/api/fun-fact").status_code == 404


def test_profile_edits_apply_without_restart(make_client, tmp_path):
    client = make_client()
    path = tmp_path / "content" / "profile.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["fun_facts"] = ["I debug with print statements."]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert client.get("/api/fun-fact").json() == {"fact": "I debug with print statements."}


def test_security_headers_and_request_id(client):
    r = client.get("/api/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_root_without_frontend_points_to_docs(client):
    assert client.get("/").json()["docs"] == "/docs"


def test_serves_spa_when_built(make_client, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app shell</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    client = make_client(frontend_dist=dist)

    assert "app shell" in client.get("/").text
    assert "app shell" in client.get("/projects/some-project").text  # client-side route
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/favicon.svg").text == "<svg/>"
    assert client.get("/api/does-not-exist").status_code == 404
    assert "app shell" in client.get("/../../etc/passwd").text  # no path traversal


def test_openapi_schema(client):
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "Personal API"
    assert "/api/chat/stream" in schema["paths"]
