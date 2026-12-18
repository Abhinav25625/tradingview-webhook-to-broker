import dataclasses
import io
import json
import socket
import urllib.error

import pytest

from hook import broker
from hook.alert import Alert
from hook.kite import build_kite_order

REFUSAL = (
    "Refusing to start in live mode:\n"
    " - LIVE_ENABLED is False in hook/broker.py\n"
    " - KITE_API_KEY / KITE_ACCESS_TOKEN look like dummy values\n"
    'Nothing was sent. Set MODE=paper, or read README "Going live".')


def live(settings, **kw):
    return dataclasses.replace(settings, mode="live", **kw)


def test_live_refused_with_exact_text(settings):
    with pytest.raises(SystemExit) as e:
        broker.check_live_allowed(live(settings))
    assert str(e.value) == REFUSAL


def test_live_refused_with_dummy_keys_even_if_enabled(settings,
                                                      monkeypatch):
    monkeypatch.setattr(broker, "LIVE_ENABLED", True)
    with pytest.raises(SystemExit) as e:
        broker.check_live_allowed(live(settings))
    assert "dummy" in str(e.value) and "LIVE_ENABLED" not in str(e.value)


def test_live_refused_when_flag_off_with_real_looking_keys(settings):
    s = live(settings, kite_api_key="abc123", kite_access_token="xyz789")
    with pytest.raises(SystemExit) as e:
        broker.check_live_allowed(s)
    assert "LIVE_ENABLED is False" in str(e.value)


def test_paper_never_opens_a_socket(settings, monkeypatch):
    def no_socket(*a, **k):
        raise AssertionError("socket opened in paper mode")
    monkeypatch.setattr(socket.socket, "connect", no_socket)
    a = Alert("ACC", "NSE", "buy", 1)
    a.key = "abcd1234"
    assert broker.send(build_kite_order(a, settings),
                       settings)["status"] == "paper_order"


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_live_stub_success_and_request_shape(settings, monkeypatch):
    monkeypatch.setattr(broker, "LIVE_ENABLED", True)
    seen = {}

    def opener(req, timeout):
        seen.update(req=req, timeout=timeout)
        return Resp(b'{"status": "success",'
                    b' "data": {"order_id": "151220000000000"}}')

    a = Alert("ACC", "NSE", "buy", 1)
    a.key = "abcd1234"
    s = live(settings)
    out = broker.send_live(build_kite_order(a, s), s, opener=opener)
    assert out == {"status": "live_sent", "order_id": "151220000000000"}
    req = seen["req"]
    assert req.get_method() == "POST"
    assert req.full_url == "https://api.kite.trade/orders/regular"
    assert req.get_header("X-kite-version") == "3"
    assert b"tradingsymbol=ACC" in req.data
    assert seen["timeout"] == 2.0


def test_send_live_refuses_when_flag_off(settings):
    def opener(req, timeout):
        raise AssertionError("opener called with LIVE_ENABLED False")

    a = Alert("ACC", "NSE", "buy", 1)
    a.key = "abcd1234"
    s = live(settings)
    with pytest.raises(RuntimeError, match="LIVE_ENABLED is False"):
        broker.send(build_kite_order(a, s), s)
    with pytest.raises(RuntimeError, match="LIVE_ENABLED is False"):
        broker.send_live(build_kite_order(a, s), s, opener=opener)


def test_live_stub_broker_error(settings, monkeypatch):
    monkeypatch.setattr(broker, "LIVE_ENABLED", True)
    body = json.dumps({"status": "error", "message": "Insufficient",
                       "error_type": "InputException"}).encode()

    def opener(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad", {},
                                     io.BytesIO(body))

    a = Alert("ACC", "NSE", "buy", 1)
    a.key = "abcd1234"
    out = broker.send_live(build_kite_order(a, settings), settings,
                           opener=opener)
    assert out == {"status": "broker_error",
                   "error_type": "InputException",
                   "message": "Insufficient"}
