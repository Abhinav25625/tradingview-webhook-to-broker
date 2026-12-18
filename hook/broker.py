"""Paper mode prints the order. Live mode is a disabled stub."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from hook.config import looks_dummy
from hook.kite import KITE_URL, masked_auth, to_form_body

LIVE_ENABLED = False  # read README "Going live" first
IND = " " * 10


def send(req, s) -> dict:
    if s.mode == "paper":
        print_paper(req)
        return {"status": "paper_order", "sent": False}
    return send_live(req, s)  # stub, off by default


def print_paper(req) -> None:
    out = [IND + "PAPER ORDER - nothing was sent. Kite would get:",
           IND + f"{req.method} {req.url}"]
    for name, value in req.headers.items():
        if name == "Authorization":
            value = masked_auth(req)
        out.append(IND + f"{name}: {value}")
    out += [IND + f"  {k}={v}" for k, v in req.form.items()]
    print("\n".join(out), flush=True)


def check_live_allowed(s) -> None:
    """Called at startup. Live needs all three conditions."""
    if s.mode != "live":
        return
    problems = []
    if not LIVE_ENABLED:
        problems.append("LIVE_ENABLED is False in hook/broker.py")
    if looks_dummy(s.kite_api_key) or looks_dummy(s.kite_access_token):
        problems.append("KITE_API_KEY / KITE_ACCESS_TOKEN look like"
                        " dummy values")
    if problems:
        raise SystemExit(
            "Refusing to start in live mode:\n"
            + "\n".join(f" - {p}" for p in problems)
            + '\nNothing was sent. Set MODE=paper, or read README'
            ' "Going live".')


# STUB. NOT RUN IN THE VIDEO. NEEDS YOUR OWN KEYS, A STATIC IP
# REGISTERED WITH ZERODHA, AND LIVE_ENABLED = True. YOU ARE
# RESPONSIBLE FOR ORDERS IT SENDS.
def send_live(req, s, opener=urllib.request.urlopen) -> dict:
    if not LIVE_ENABLED:  # second lock, also if create_app runs elsewhere
        raise RuntimeError("live is off: LIVE_ENABLED is False")
    http = urllib.request.Request(
        KITE_URL, data=to_form_body(req.form).encode(),
        headers={**req.headers,
                 "User-Agent": "tradingview-webhook-to-broker/1.0"},
        method="POST")
    try:
        with opener(http, timeout=2.0) as resp:
            reply = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())
        except ValueError:
            raise e
        return {"status": "broker_error",
                "error_type": err.get("error_type"),
                "message": err.get("message")}
    if reply.get("status") == "success":
        return {"status": "live_sent",
                "order_id": reply["data"]["order_id"]}
    return {"status": "broker_error",
            "error_type": reply.get("error_type"),
            "message": reply.get("message")}
