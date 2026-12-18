"""POST /webhook: the whole request flow in one place."""
from __future__ import annotations

import time
from datetime import datetime

from flask import Flask, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.middleware.proxy_fix import ProxyFix

from hook.alert import Reject, read_json, validate
from hook.broker import send
from hook.capture import write_capture
from hook.guard import DuplicateGuard, check_secret, order_key
from hook.kite import build_kite_order
from hook.logs import mask_data, mask_raw, write_log

IND = " " * 10


def rejected(r: Reject) -> dict:
    key = "errors" if isinstance(r.error, list) else "error"
    return {"status": "rejected", key: r.error}


def console_lines(r: Reject, mime: str, data: dict) -> list[str]:
    if isinstance(r.error, list):
        n = len(r.error)
        return [f"400 {n} problem{'s' * (n != 1)}:"] + [
            f"  {e}" for e in r.error]
    if r.status == 401:
        which = "wrong" if data.get("secret") else "missing"
        return [f"401 secret {which} (secret: ***)"]
    text = r.error.split(":")[0]
    if r.status == 400 and text.startswith("not valid JSON"):
        text += f" ({mime})"
    return [f"{r.status} {text}"]


def create_app(settings, clock=time.monotonic, sender=send) -> Flask:
    s = settings
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10_000
    app.json.sort_keys = False
    if s.proxy_hops > 0:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=s.proxy_hops)
    guard = DuplicateGuard(s.dup_window_s, clock)

    def say(*lines: str) -> None:
        print("\n".join(lines), flush=True)

    def head(raw: bytes) -> str:
        mime = (request.content_type or "none").split(";")[0].strip()
        now = datetime.now().strftime("%H:%M:%S")
        return f"{now}  POST /webhook  {mime}  {len(raw)} B"

    def done(status, body, raw, data=None, key=""):
        err = body.get("errors") or body.get("error") or ""
        shown = mask_data(data) if isinstance(data, dict) else None
        entry = {
            "remote": request.remote_addr,
            "content_type": request.content_type or "",
            "bytes": len(raw), "status_code": status,
            "result": body.get("status"), "key": key,
            "error": err,
            "body": shown if shown is not None
            else mask_raw(raw.decode("utf-8", "replace")),
        }
        write_log(s.log_dir, entry)
        if s.capture:
            write_capture(s.capture_dir, status, request.method,
                          request.path, dict(request.headers),
                          request.remote_addr or "", raw)
        return jsonify(body), status

    @app.get("/health")
    def health():
        return jsonify({"ok": True, "mode": s.mode})

    @app.post("/webhook")
    def webhook():
        if s.trusted_ips and request.remote_addr not in s.trusted_ips:
            say(f"{datetime.now():%H:%M:%S}  403 ip not allowed "
                f"({request.remote_addr})")
            return done(403, {"status": "rejected",
                              "error": "ip not allowed"}, b"")
        try:
            raw = request.get_data(cache=False)  # not get_json()
        except RequestEntityTooLarge:
            say(f"{datetime.now():%H:%M:%S}  413 body too large")
            return done(413, {"status": "rejected",
                              "error": "body over 10,000 bytes"}, b"")
        mime = (request.content_type or "").split(";")[0].strip()
        data: dict = {}
        try:
            data = read_json(raw, request.content_type or "")
            check_secret(data, s.secret)
            alert = validate(data, s)
        except Reject as r:
            say(head(raw), *[IND + t for t in
                             console_lines(r, mime, data)])
            return done(r.status, rejected(r), raw, data)
        alert.key = order_key(alert)
        ago = guard.first_seen(alert.key)
        if ago is not None:
            say(head(raw), IND + f"DUPLICATE key {alert.key}, first"
                f" seen {ago:.1f} s ago: ignored")
            return done(200, {"status": "duplicate",
                              "first_seen_s_ago": round(ago, 1)},
                        raw, data, alert.key)
        say(head(raw), IND + "secret ok · fields ok · new alert"
            f" (key {alert.key})")
        kite = None
        try:
            kite = build_kite_order(alert, s)
            result = sender(kite, s)
        except Exception as e:  # never a 5xx after the guard
            result = {"status": "send_failed", "error": str(e)}
            say(IND + f"send_failed: {e}")
        body = result | {"key": alert.key, "alert": alert.public()}
        if kite is not None:
            body["kite"] = kite.form
        return done(200, body, raw, data, alert.key)

    return app
