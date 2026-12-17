from datetime import date, timedelta

from app.services.metrics import streak


def days_ago(n: int) -> str:
    return (date.today() - timedelta(days=n)).isoformat()


def test_log_needs_key(client):
    r = client.post("/api/log", json={"metric": "steps", "value": 1000})
    assert r.status_code == 401


def test_log_and_overwrite(client, key_headers):
    entry = {"metric": "screen_time_min", "device": "Phone", "value": 120}
    assert client.post("/api/log", json=entry, headers=key_headers).json() == {"saved": 1}
    entry["value"] = 245  # re-sending the same day/metric/device overwrites
    client.post("/api/log", json=entry, headers=key_headers)

    series = client.get("/api/stats/screen_time_min", params={"days": 3}).json()
    assert series["days"][-1] == date.today().isoformat()
    assert series["series"] == {"phone": [None, None, 245]}  # gaps stay None


def test_invalid_metric(client, key_headers):
    r = client.post("/api/log", json={"metric": "Bad-Name", "value": 1}, headers=key_headers)
    assert r.status_code == 422
    assert client.get("/api/stats/Bad-Name").status_code == 422


def test_bulk_and_summary(client, key_headers):
    entries = [
        {"metric": "workout_min", "value": 30, "day": days_ago(1)},
        {"metric": "workout_min", "value": 45, "day": days_ago(2)},
        {"metric": "workout_min", "value": 20, "day": days_ago(4)},
        {"metric": "screen_time_min", "value": 200, "device": "phone"},
        {"metric": "screen_time_min", "value": 100, "device": "laptop"},
    ]
    assert client.post("/api/log/bulk", json=entries, headers=key_headers).json() == {"saved": 5}

    s = client.get("/api/stats/summary").json()
    assert s["today"]["screen_time_min"] == 300
    assert s["today"]["workout_min"] is None
    assert s["screen_time_7d_avg_min"] == 300
    assert s["workout_days_30d"] == 3
    assert s["workout_minutes_30d"] == 95
    assert s["workout_streak"] == 2  # today not logged yet, so it counts from yesterday

    metrics = {m["metric"]: m["entries"] for m in client.get("/api/stats/metrics").json()}
    assert metrics == {"screen_time_min": 2, "workout_min": 3}


def test_bulk_limit(client, key_headers):
    entries = [{"metric": "steps", "value": i} for i in range(501)]
    assert client.post("/api/log/bulk", json=entries, headers=key_headers).status_code == 413


def test_recent_and_delete(client, auth_headers):
    client.post("/api/log", json={"metric": "steps", "value": 9000, "note": "walk"}, headers=auth_headers)
    recent = client.get("/api/log/recent", headers=auth_headers).json()
    assert recent[0]["note"] == "walk"

    params = {"day": date.today().isoformat(), "metric": "steps"}
    assert client.delete("/api/log", params=params, headers=auth_headers).json() == {"deleted": 1}
    assert client.delete("/api/log", params=params, headers=auth_headers).status_code == 404


def test_streak():
    assert streak([]) == 0
    assert streak([1, 1, None]) == 2
    assert streak([1, 1, 1]) == 3
    assert streak([1, None, None]) == 0
    assert streak([None, 5, 0, 5, 5]) == 2
