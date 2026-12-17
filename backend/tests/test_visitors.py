import json

from app.services import assistant

MESSAGE = {"name": "Ada", "email": "ada@example.com", "subject": "Hi", "message": "Loved your projects!"}


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


# ---------- contact ----------


def test_contact_flow(client, auth_headers):
    assert client.post("/api/contact", json=MESSAGE).status_code == 201
    inbox = client.get("/api/admin/messages", headers=auth_headers).json()
    assert len(inbox) == 1 and inbox[0]["body"] == "Loved your projects!" and not inbox[0]["read"]

    msg_id = inbox[0]["id"]
    r = client.patch(f"/api/admin/messages/{msg_id}", json={"read": True}, headers=auth_headers)
    assert r.json()["read"] is True
    assert client.get("/api/admin/messages", params={"unread": True}, headers=auth_headers).json() == []

    assert client.delete(f"/api/admin/messages/{msg_id}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/admin/messages/{msg_id}", headers=auth_headers).status_code == 404


def test_contact_validation(client):
    assert client.post("/api/contact", json={**MESSAGE, "email": "not-an-email"}).status_code == 422
    assert client.post("/api/contact", json={**MESSAGE, "message": "short"}).status_code == 422


def test_contact_honeypot_drops_bots(client, auth_headers):
    r = client.post("/api/contact", json={**MESSAGE, "website": "http://spam.example"})
    assert r.status_code == 201  # looks accepted to the bot...
    assert client.get("/api/admin/messages", headers=auth_headers).json() == []  # ...but isn't stored


def test_contact_rate_limit(make_client):
    client = make_client(contact_limit_per_hour=2)
    assert client.post("/api/contact", json=MESSAGE).status_code == 201
    assert client.post("/api/contact", json=MESSAGE).status_code == 201
    assert client.post("/api/contact", json=MESSAGE).status_code == 429


# ---------- analytics ----------


def test_page_views(client, auth_headers):
    for path in ["/", "/", "/projects/", "/blog/how-this-site-works?ref=x"]:
        assert client.post("/api/analytics/view", json={"path": path}).status_code == 204
    assert client.post("/api/analytics/view", json={"path": "not a path"}).status_code == 422

    stats = client.get("/api/admin/analytics", params={"days": 7}, headers=auth_headers).json()
    assert stats["total"] == 4
    assert stats["views"][-1] == 4
    assert stats["top_paths"][0] == {"path": "/", "views": 2}
    assert {"path": "/blog/how-this-site-works", "views": 1} in stats["top_paths"]
    assert client.get("/api/admin/overview", headers=auth_headers).json()["views_30d"] == 4


# ---------- assistant ----------


def test_chat_retrieval_mode(client):
    r = client.post("/api/chat", json={"question": "Which project uses LangGraph?"})
    body = r.json()
    assert r.status_code == 200
    assert body["mode"] == "retrieval"
    assert "Multi-Agent Research Assistant" in body["answer"]
    assert body["sources"][0]["url"] == "/projects/multi-agent-research-assistant"


def test_chat_uses_stats(client, key_headers):
    client.post("/api/log", json={"metric": "workout_min", "value": 40}, headers=key_headers)
    body = client.post("/api/chat", json={"question": "How often does Ganesh go to the gym?"}).json()
    assert "worked out on 1 of the last 30 days" in body["answer"]


def test_chat_validation(client):
    assert client.post("/api/chat", json={"question": ""}).status_code == 422
    assert client.post("/api/chat", json={"question": "x" * 501}).status_code == 422


def test_chat_stream_events(client):
    r = client.post("/api/chat/stream", json={"question": "Where does Ganesh study?"})
    assert r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    assert [e for e, _ in events] == ["sources", "delta", "done"]
    assert "Sethu Institute of Technology" in events[1][1]["text"]
    assert events[2][1] == {"mode": "retrieval"}


def test_chat_llm_mode(make_client, monkeypatch):
    seen = {}

    def fake_llm(question, history, hits, settings, name):
        seen.update(question=question, history=history, titles=[d.title for d, _ in hits], name=name)
        yield "Ganesh studies "
        yield "at Sethu Institute of Technology."

    monkeypatch.setattr(assistant, "llm_stream", fake_llm)
    client = make_client(anthropic_api_key="sk-test")
    assert client.get("/api/health").json()["assistant"] == "llm"

    history = [{"role": "assistant", "content": "Hi!"}, {"role": "user", "content": "Hello"}]
    r = client.post("/api/chat/stream", json={"question": "Where does he study?", "history": history})
    events = parse_sse(r.text)
    assert [e for e, _ in events] == ["sources", "delta", "delta", "done"]
    assert events[-1][1] == {"mode": "llm"}
    assert seen["name"] == "Ganesh"
    assert "About Ganesh" in seen["titles"]


def test_chat_falls_back_when_claude_fails(make_client, monkeypatch):
    import anthropic
    import httpx2

    def broken(*args, **kwargs):
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
        yield  # pragma: no cover

    monkeypatch.setattr(assistant, "llm_stream", broken)
    client = make_client(anthropic_api_key="sk-test")
    body = client.post("/api/chat", json={"question": "What languages does Ganesh know?"}).json()
    assert body["mode"] == "retrieval"
    assert "Java, Python" in body["answer"]


def test_chat_rate_limit(make_client):
    client = make_client(chat_limit_per_hour=1)
    assert client.post("/api/chat", json={"question": "hi"}).status_code == 200
    assert client.post("/api/chat/stream", json={"question": "hi"}).status_code == 429


def test_messages_for_claude_start_with_user():
    from app.schemas import ChatTurn

    history = [ChatTurn(role="assistant", content="Hello!"), ChatTurn(role="user", content="Hi")]
    msgs = assistant._messages("What now?", history, [])
    assert msgs[0] == {"role": "user", "content": "Hi"}
    assert msgs[-1]["role"] == "user" and "What now?" in msgs[-1]["content"]
