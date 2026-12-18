"""python selftest.py [--server URL] [--url PUBLIC_URL] [--only url]"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import urllib.error
import urllib.request

from hook.config import load_settings, looks_dummy
from hook.urlcheck import check_public_url

COL = {"PASS": "32", "FAIL": "31", "NOTE": "33"}


def paint(tag: str) -> str:
    if not sys.stdout.isatty():
        return tag
    return f"\033[{COL[tag]}m{tag}\033[0m"


def post(base: str, body: bytes, ctype: str | None):
    headers = {"User-Agent": "tv-selftest/1.0"}
    if ctype:
        headers["Content-Type"] = ctype
    req = urllib.request.Request(base + "/webhook", data=body,
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


class Report:
    def __init__(self):
        self.passed = self.total = self.fails = self.notes = 0

    def line(self, tag: str, text: str) -> None:
        print(f" {paint(tag)}  {text}")
        if tag == "FAIL":
            self.fails += 1
        if tag == "NOTE":
            self.notes += 1

    def check(self, ok: bool, text: str) -> None:
        self.total += 1
        self.passed += ok
        self.line("PASS" if ok else "FAIL", text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--url")
    ap.add_argument("--only", choices=["url"])
    a = ap.parse_args()
    r = Report()
    s = load_settings()
    base = a.server or f"http://{s.host}:{s.port}"
    if a.only != "url":
        run_server_checks(r, s, base)
    if a.url:
        results = check_public_url(a.url)
        bad = [x for x in results if x[0] == "FAIL"]
        r.total += 1
        if bad:
            for tag, text in sorted(results, key=lambda x: x[0] != "FAIL"):
                if tag != "PASS":
                    print(f" {paint(tag)}  {text}")
            r.fails += len(bad)
        else:
            r.passed += 1
            ok = [t for tag, t in results if tag == "PASS"]
            print(f" {paint('PASS')}  public URL        "
                  + ", ".join(ok))
            for tag, text in results:
                if tag == "NOTE":
                    r.line("NOTE", text)
    tail = f"{r.passed}/{r.total} checks passed"
    if r.notes:
        tail += f", {r.notes} note{'s' * (r.notes != 1)}"
    print(tail)
    return r.fails


def run_server_checks(r: Report, s, base: str) -> None:
    print(f"Self-test  server {base}  mode: {s.mode}")
    r.check(len(s.secret) >= 16, f"secret set ({len(s.secret)} chars)")
    if looks_dummy(s.secret):
        r.line("NOTE", "still the demo secret: change it before"
               " real use")
    try:
        with urllib.request.urlopen(base + "/health", timeout=5) as h:
            health = json.loads(h.read())
    except (urllib.error.URLError, OSError):
        r.check(False, "server answers /health (is app.py running?)")
        return
    r.check(True, "server answers /health")
    if health.get("mode") == "live":
        r.check(False, "server is in LIVE mode: self-test only runs"
                " against paper mode")
        return
    good = {"secret": s.secret, "symbol": "ACC", "exchange": "NSE",
            "side": "buy", "qty": 1, "price": 1234.5,
            "id": "selftest-" + secrets.token_hex(3)}
    body = json.dumps(good, indent=2).encode()
    st, rep = post(base, body, "application/json")
    r.check(st == 200 and rep.get("status") == "paper_order",
            f"good alert        -> {st} {rep.get('status')}")
    st, rep = post(base, body, "application/json")
    r.check(st == 200 and rep.get("status") == "duplicate",
            f"same alert again  -> {st} {rep.get('status')}")
    bad = dict(good, secret=s.secret[:-1] + "!")
    st, rep = post(base, json.dumps(bad).encode(), "application/json")
    r.check(st == 401, f"wrong secret      -> {st}")
    broken = ('{\n  "secret": "x",\n  "symbol": ACC,\n  "side": "buy"\n}'
              ).encode()
    st, rep = post(base, broken, "text/plain")
    err = str(rep.get("error", ""))
    ok = st == 400 and "line 3 col 13" in err
    r.check(ok, f"broken JSON       -> {st}"
            + (" (line 3 col 13)" if ok else ""))
    st, rep = post(base, b"symbol=ACC",
                   "application/x-www-form-urlencoded")
    r.check(st == 415, f"form data         -> {st}")


if __name__ == "__main__":
    sys.exit(main())
