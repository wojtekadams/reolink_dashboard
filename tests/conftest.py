import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Config is read at import time, so point it at a temp location first.
os.environ.setdefault("NVR_IP", "192.0.2.1")  # TEST-NET, never reachable
os.environ.setdefault("NVR_PASS", "secret-pass")


@pytest.fixture
def appmod(tmp_path, monkeypatch):
    import app

    monkeypatch.setattr(app, "DB_FILE", str(tmp_path / "history.db"))
    app.init_db()
    with app._latest_lock:
        app._latest["ts"] = 0
        app._latest["cameras"] = {}
    app._snap_cache.clear()
    app._snap_fetch_locks.clear()
    app._devinfo_cache.clear()
    return app


@pytest.fixture
def client(appmod):
    return appmod.app.test_client()


def make_cam(ch, percent=80, online=1, **batt):
    battery = {"batteryPercent": percent, "voltage": 4012, "temperature": 21,
               "current": -120, "chargeStatus": "discharging", **batt}
    return {"channel": ch, "name": f"Cam {ch}", "online": online, "sleep": 0,
            "uid": f"UID{ch}", "battery": battery if percent is not None else None}
