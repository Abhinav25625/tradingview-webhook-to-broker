import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from hook.capture import parse_http_file, write_capture
from hook.server import create_app

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def live_server(settings):
    srv = make_server("127.0.0.1", 0, create_app(settings))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv.server_port
    srv.shutdown()


@pytest.mark.real_urlopen
def test_capture_then_replay_gives_200_then_duplicate(live_server,
                                                      settings):
    import urllib.request
    body = (ROOT / "samples/tv_alert.http").read_bytes().split(
        b"\n\n", 1)[1].replace(b"dummy-secret-for-this-demo-only",
                               b"test-secret-0123456789")
    req = urllib.request.Request(
        f"http://127.0.0.1:{live_server}/webhook", data=body,
        headers={"Content-Type": "application/json"})
    assert urllib.request.urlopen(req).status == 200
    caps = sorted(Path(settings.capture_dir).glob("*_200.http"))
    assert len(caps) == 1
    out = subprocess.run(
        [sys.executable, "replay.py", str(caps[0]), "--url",
         f"http://127.0.0.1:{live_server}/webhook", "--times", "2",
         "--delay", "0"], cwd=ROOT, capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "WEBHOOK_SECRET": "t" * 20})
    assert out.returncode == 0, out.stderr
    assert out.stdout.count("<- 200") == 2
    assert out.stdout.count('"status": "duplicate"') == 2


def test_parse_http_file_exact_bytes(tmp_path):
    body = b'{"a":\n 1}\n\n'
    p = tmp_path / "a.http"
    p.write_bytes(b"POST /webhook\nContent-Type: text/plain\n"
                  b"X-Body-Bytes: 11\n\n" + body)
    m, path, h, b = parse_http_file(p)
    assert (m, path, h["Content-Type"]) == ("POST", "/webhook",
                                            "text/plain")
    assert b == body[:11]
    q = tmp_path / "b.http"
    q.write_bytes(b"POST /webhook\nContent-Type: text/plain\n\n"
                  + json.dumps({"k": 1}).encode() + b"\n")
    assert parse_http_file(q)[3] == b'{"k": 1}'


def test_rotation_keeps_50(tmp_path):
    for i in range(55):
        write_capture(tmp_path, 200, "POST", "/webhook",
                      {"Content-Type": "text/plain"}, "127.0.0.1",
                      b"x")
    assert len(list(tmp_path.glob("*.http"))) == 50
