from conftest import PASSWORD


def test_login_and_me(client, auth_headers):
    assert client.get("/api/auth/me", headers=auth_headers).json() == {"user": "admin"}
    assert client.get("/api/auth/me").status_code == 401


def test_wrong_password(client):
    r = client.post("/api/auth/login", json={"password": "nope"})
    assert r.status_code == 401


def test_login_is_rate_limited(make_client):
    client = make_client(login_limit_per_15min=3)
    for _ in range(3):
        assert client.post("/api/auth/login", json={"password": "nope"}).status_code == 401
    r = client.post("/api/auth/login", json={"password": PASSWORD})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0


def test_tokens_from_another_secret_are_rejected(make_client):
    a = make_client(secret_key="one" * 16)
    token = a.post("/api/auth/login", json={"password": PASSWORD}).json()["access_token"]
    b = make_client(secret_key="two" * 16)
    assert b.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_admin_disabled_without_credentials(make_client):
    client = make_client(api_key=None, admin_password=None)
    assert client.post("/api/auth/login", json={"password": "x"}).status_code == 503
    assert client.get("/api/admin/overview").status_code == 503


def test_api_key_works_for_admin_routes(client, key_headers):
    assert client.get("/api/admin/overview", headers=key_headers).status_code == 200
    assert client.get("/api/admin/overview", headers={"X-API-Key": "wrong"}).status_code == 401


def test_overview(client, auth_headers):
    body = client.get("/api/admin/overview", headers=auth_headers).json()
    assert body["projects"] == 5
    assert body["posts"] == 1
    assert body["unread_messages"] == 0
