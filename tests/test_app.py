import sqlite3
import time

import pytest
from conftest import make_cam


@pytest.mark.parametrize("batt,expected", [
    (None, None), ({}, None),
    ({"chargeStatus": "charging"}, 1),
    ({"chargeStatus": "chargeComplete"}, 1),
    ({"chargeStatus": "discharging"}, 0),
    ({"adapterStatus": "charging"}, 1),
    ({"current": 150}, 1),
    ({"current": -20}, 0),
    ({"chargeStatus": "weird"}, None),
])
def test_is_charging(appmod, batt, expected):
    assert appmod.is_charging(batt) == expected


def test_serialize_camera(appmod):
    data = appmod.serialize_camera(make_cam(2, percent=40))
    assert data["battery"]["percent"] == 40
    assert data["battery"]["voltage_v"] == 4.01
    assert data["battery"]["charging"] == 0
    assert data["offline"] is False
    assert appmod.serialize_camera(make_cam(3, percent=None))["battery"] is None


def test_store_poll_and_retention(appmod):
    now = int(time.time())
    old = now - (appmod.RETENTION_DAYS + 1) * 86400
    appmod.store_poll(old, {0: make_cam(0, percent=10)})
    appmod.store_poll(now, {0: make_cam(0, percent=90)})
    with sqlite3.connect(appmod.DB_FILE) as db:
        rows = db.execute("SELECT ts, percent FROM battery_history").fetchall()
    assert rows == [(now, 90)]


def test_history_endpoint_validates_hours(appmod, client):
    appmod.store_poll(int(time.time()), {0: make_cam(0, percent=77)})
    r = client.get("/api/camera/0/history?hours=abc")
    assert r.status_code == 200
    assert r.json["hours"] == appmod.HISTORY_HOURS
    assert r.json["points"][0]["percent"] == 77
    assert client.get("/api/camera/0/history?hours=999999").json["hours"] == \
        appmod.MAX_HISTORY_HOURS
    assert client.get("/api/camera/0/history?hours=-5").json["hours"] == 1


def test_cameras_endpoint(appmod, client):
    with appmod._latest_lock:
        appmod._latest.update(ts=123, cameras={1: make_cam(1), 0: make_cam(0, online=0)})
    data = client.get("/api/cameras").json
    assert data["updated"] == 123
    assert [c["channel"] for c in data["cameras"]] == [0, 1]
    assert data["cameras"][0]["offline"] is True


def test_camera_detail_caches_devinfo(appmod, client, monkeypatch):
    with appmod._latest_lock:
        appmod._latest["cameras"] = {0: make_cam(0)}
    calls = []
    monkeypatch.setattr(appmod.client, "get_dev_info",
                        lambda ch: calls.append(ch) or {"serial": "SN1", "model": "Argus"})
    assert client.get("/api/camera/0").json["serial"] == "SN1"
    assert client.get("/api/camera/0").json["model"] == "Argus"
    assert calls == [0]
    assert client.get("/api/camera/9").status_code == 404


def test_snapshot_cached_and_unknown_channel(appmod, client, monkeypatch):
    with appmod._latest_lock:
        appmod._latest["cameras"] = {0: make_cam(0)}
    calls = []
    monkeypatch.setattr(appmod.client, "snapshot", lambda ch: calls.append(ch) or b"\xff\xd8jpg")
    assert client.get("/api/camera/0/snapshot").data == b"\xff\xd8jpg"
    assert client.get("/api/camera/0/snapshot").status_code == 200
    assert calls == [0]
    assert client.get("/api/camera/5/snapshot").status_code == 404


def test_snapshot_failure_without_cache(appmod, client, monkeypatch):
    with appmod._latest_lock:
        appmod._latest["cameras"] = {0: make_cam(0)}
    monkeypatch.setattr(appmod.client, "snapshot", lambda ch: None)
    assert client.get("/api/camera/0/snapshot").status_code == 502


def test_debug_disabled_by_default(appmod, client, monkeypatch):
    monkeypatch.setattr(appmod, "ENABLE_DEBUG_API", False)
    assert client.get("/api/debug").status_code == 404


def test_hdd_endpoint(appmod, client, monkeypatch):
    monkeypatch.setattr(appmod.client, "get_hdd_info",
                        lambda: [{"number": 0, "capacity": 1000, "size": 250}])
    d = client.get("/api/hdd").json[0]
    assert d["used_mb"] == 750 and d["used_pct"] == 75.0


def test_healthz_and_index(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json["status"] == "ok"
    assert client.get("/").status_code == 200
