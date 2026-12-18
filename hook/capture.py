"""Save requests as .http files and read them back for replay."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

KEEP = 50


def write_capture(cap_dir, status: int, method: str, path: str,
                  headers: dict, remote: str, body: bytes) -> Path:
    d = Path(cap_dir)
    d.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = d / f"{stamp}_{status}.http"
    n = 1
    while name.exists():
        n += 1
        name = d / f"{stamp}-{n}_{status}.http"
    lines = [f"{method} {path}"]
    ctype = headers.get("Content-Type")
    if ctype:
        lines.append(f"Content-Type: {ctype}")
    agent = headers.get("User-Agent")
    if agent:
        lines.append(f"User-Agent: {agent}")
    lines += [f"X-Remote-Addr: {remote}", f"X-Body-Bytes: {len(body)}", ""]
    name.write_bytes("\n".join(lines).encode() + b"\n" + body)
    for old in sorted(d.glob("*.http"))[:-KEEP]:
        old.unlink()
    return name


def parse_http_file(path) -> tuple[str, str, dict, bytes]:
    """-> (method, path, headers, body). Body = exact bytes."""
    raw = Path(path).read_bytes()
    head, sep, body = raw.partition(b"\n\n")
    lines = head.decode().split("\n")
    method, _, target = lines[0].strip().partition(" ")
    headers = {}
    for line in lines[1:]:
        if ":" in line:
            k, _, v = line.partition(":")
            headers[k.strip()] = v.strip()
    size = headers.get("X-Body-Bytes")
    if size is not None:
        body = body[:int(size)]
    elif body.endswith(b"\n"):
        body = body[:-1]
    return method, target.strip(), headers, body
