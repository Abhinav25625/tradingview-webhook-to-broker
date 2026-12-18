"""python replay.py FILE [--url URL] [--times N] [--delay S]

Re-send a saved request (.http file) to the server.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
import time
import urllib.error
import urllib.request

from hook.capture import parse_http_file
from hook.config import load_settings

SKIP = {"host", "content-length", "connection", "accept-encoding"}


def wrap_dict(d: dict, indent: int, width: int = 60) -> str:
    items = [f"{json.dumps(k)}: {json.dumps(v)}" for k, v in d.items()]
    rows, cur = [], ""
    for it in items:
        if cur and len(cur) + len(it) + 2 > width:
            rows.append(cur)
            cur = ""
        cur += (", " if cur else "") + it
    rows.append(cur)
    return "{" + (",\n" + " " * (indent + 1)).join(rows) + "}"


def wrap_text(text: str, width: int = 62) -> str:
    """Long strings continue on the next line (display only)."""
    if len(text) <= width:
        return json.dumps(text)
    rows = textwrap.wrap(text, width)
    return json.dumps(rows[0] + " ")[:-1] + "".join(
        "\n    " + r + (" " if i < len(rows) - 2 else "")
        for i, r in enumerate(rows[1:])) + '"'


def show(reply: dict, full: bool) -> None:
    keys = [k for k in reply if full or k != "kite"]
    print("{")
    for n, k in enumerate(keys):
        v = reply[k]
        comma = "," if n < len(keys) - 1 else ""
        if isinstance(v, dict):
            text = wrap_dict(v, len(f'  "{k}": '))
        elif isinstance(v, list):
            text = "[\n" + ",\n".join(
                "    " + wrap_text(x) for x in v) + "\n  ]"
        elif isinstance(v, str):
            text = wrap_text(v)
        else:
            text = json.dumps(v)
        print(f'  "{k}": {text}{comma}')
    print("}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--url")
    ap.add_argument("--times", type=int, default=1)
    ap.add_argument("--delay", type=float, default=5.0)
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    method, path, headers, body = parse_http_file(a.file)
    if a.url:
        url = a.url
    else:
        s = load_settings()
        url = f"http://{s.host}:{s.port}{path}"
    send_h = {k: v for k, v in headers.items()
              if k.lower() not in SKIP and not k.lower().startswith("x-")}
    if not any(k.lower() == "user-agent" for k in send_h):
        send_h["User-Agent"] = "tv-replay/1.0"
    code = 0
    for i in range(a.times):
        if i:
            print(f"   ... waiting {a.delay:g} s"
                  " (TradingView resends after 5 s)", flush=True)
            time.sleep(a.delay)
        ctype = headers.get("Content-Type", "no content type")
        print(f"-> {method} {url}  ({ctype}, {len(body)} bytes)",
              flush=True)
        req = urllib.request.Request(url, data=body, headers=send_h,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                status, text = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, text = e.code, e.read()
        except urllib.error.URLError as e:
            if os.environ.get("REPLAY_DEBUG"):
                print(repr(e))
            base = url.split("/webhook")[0]
            print(f'cannot reach {base}: is "python app.py" running?')
            return 2
        print(f"<- {status}")
        try:
            show(json.loads(text), a.full)
        except ValueError:
            print(text.decode("utf-8", "replace"))
        if not 200 <= status < 300:
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
