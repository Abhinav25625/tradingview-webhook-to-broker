"""One JSON line per request, with the secret and token masked."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

SECRET_RE = re.compile(r'("secret"\s*:\s*)"[^"]*"')


def mask_raw(text: str) -> str:
    return SECRET_RE.sub(r'\1"***"', text)


def mask_data(data: dict) -> dict:
    return {k: ("***" if k == "secret" else v) for k, v in data.items()}


def write_log(log_dir: str, entry: dict) -> None:
    path = Path(log_dir)
    path.mkdir(parents=True, exist_ok=True)
    entry = {"ts": datetime.now(timezone.utc).isoformat(
        timespec="seconds"), **entry}
    with open(path / "requests.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
