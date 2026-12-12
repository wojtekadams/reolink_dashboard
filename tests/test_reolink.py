import logging

import pytest
import requests

import reolink


@pytest.mark.parametrize("raw,expected", [
    ("", None), ("auto", None), ("ALL", None), ("0", None), (None, None),
    ("3", 3), (" 4 ", 4), ("-2", None), ("abc", None),
])
def test_parse_channel_limit(raw, expected):
    assert reolink._parse_channel_limit(raw) == expected


@pytest.mark.parametrize("resp,expected", [
    ([{"error": {"rspCode": -6}}], True),
    ([{"error": {"rspCode": -7}}], True),
    ([{"error": {"rspCode": -1}}], False),
    ([{"value": {}}], False),
    (None, False),
    ({"error": {"rspCode": -6}}, False),
])
def test_looks_like_auth_error(resp, expected):
    assert reolink.ReolinkClient._looks_like_auth_error(resp) is expected


def test_post_refreshes_token_once(monkeypatch):
    c = reolink.ReolinkClient()
    tokens = []
    monkeypatch.setattr(c, "get_token", lambda force=False: tokens.append(force) or "tok")
    responses = iter([[{"error": {"rspCode": -6}}], [{"value": {"ok": 1}}]])

    class R:
        status_code = 200
        def __init__(self, data): self._d = data
        def json(self): return self._d

    monkeypatch.setattr(reolink.requests, "post", lambda *a, **k: R(next(responses)))
    assert c._post([{"cmd": "X"}]) == [{"value": {"ok": 1}}]
    assert tokens == [False, True, False]


def test_stream_error_does_not_log_password(monkeypatch, caplog):
    def boom(url, params=None, **kw):
        raise requests.exceptions.ConnectionError(f"failed {url}?password={params['password']}")

    monkeypatch.setattr(reolink.requests, "get", boom)
    with caplog.at_level(logging.WARNING):
        assert reolink.ReolinkClient().open_flv(0) is None
    assert "ConnectionError" in caplog.text
    assert reolink.PASSWORD not in caplog.text


def test_poll_all_isolates_failing_channel(monkeypatch):
    c = reolink.ReolinkClient()
    status = {"status": [{"channel": 0, "name": "Door", "online": 1},
                         {"channel": 1, "online": 0}]}
    monkeypatch.setattr(c, "get_channel_status", lambda timeout=None: status)

    def post(payload, timeout=None, retry=True):
        ch = payload[0]["param"]["channel"]
        if ch == 1:
            return None
        return [{"value": {"Battery": {"batteryPercent": 55}}}]

    monkeypatch.setattr(c, "_post", post)
    res = c.poll_all()
    assert res[0]["battery"] == {"batteryPercent": 55}
    assert res[0]["name"] == "Door"
    assert res[1]["battery"] is None
    assert res[1]["name"] == "CH1"
