import dataclasses
import socket
import urllib.request

import pytest

from hook.config import load_settings
from hook.server import create_app

SECRET = "test-secret-0123456789"
GOOD = {"secret": SECRET, "symbol": "ACC", "exchange": "NSE",
        "side": "buy", "qty": 1, "price": 1234.5, "id": "t-1",
        "time": "2026-12-18T04:00:01Z"}


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


@pytest.fixture(autouse=True)
def network_guard(monkeypatch, request):
    """Only 127.0.0.1 / ::1 may be connected to, in every test."""
    real = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "::1"):
            raise AssertionError(f"network blocked in tests: {host}")
        return real(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    if "real_urlopen" not in request.keywords:
        def no_urlopen(*a, **k):
            raise AssertionError("urlopen is blocked in tests")
        monkeypatch.setattr(urllib.request, "urlopen", no_urlopen)


@pytest.fixture
def settings(tmp_path):
    s = load_settings(env_file=None, environ={
        "WEBHOOK_SECRET": SECRET, "LOG_DIR": str(tmp_path / "logs")})
    return dataclasses.replace(s, capture_dir=str(tmp_path / "captures"))


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def make_client(settings, clock):
    def make(**changes):
        s = dataclasses.replace(settings, **changes)
        return create_app(s, clock=clock).test_client()
    return make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def good():
    return dict(GOOD)
