"""Settings from one explicit .env file plus environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DUMMY_PREFIXES = ("dummy", "demo", "change-me", "changeme")
PRODUCTS = ("CNC", "NRML", "MIS", "MTF")
ORDER_TYPES = ("MARKET", "LIMIT")
KEYS = ("WEBHOOK_SECRET", "MODE", "KITE_API_KEY", "KITE_ACCESS_TOKEN",
        "KITE_PRODUCT", "ORDER_TYPE", "DEFAULT_EXCHANGE", "MAX_QTY",
        "DUP_WINDOW_SECONDS", "TRUSTED_IPS", "PROXY_HOPS", "HOST",
        "PORT", "CAPTURE_REQUESTS", "LOG_DIR")


def looks_dummy(value: str) -> bool:
    v = value.strip().lower()
    return not v or v.startswith(DUMMY_PREFIXES)


@dataclass(frozen=True)
class Settings:
    secret: str
    mode: str = "paper"
    kite_api_key: str = "demo_api_key"
    kite_access_token: str = "demo_access_token_only"
    product: str = "MIS"
    order_type: str = "MARKET"
    default_exchange: str = "NSE"
    max_qty: int = 1
    dup_window_s: float = 60.0
    trusted_ips: tuple = ()
    proxy_hops: int = 0
    host: str = "127.0.0.1"
    port: int = 8000
    capture: bool = True
    log_dir: str = "logs"
    capture_dir: str = "captures"


def read_env_file(path: Path) -> dict:
    """KEY=VALUE lines; no parent folders, no variable expansion."""
    out: dict = {}
    if not path.is_file():
        return out
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip("\"'")
    return out


def _int(raw: dict, key: str, default: int) -> int:
    try:
        return int(raw.get(key, default))
    except ValueError:
        raise SystemExit(f"config: {key} must be a whole number")


def load_settings(env_file: Path | None = REPO_ROOT / ".env",
                  environ: dict | None = None) -> Settings:
    raw = read_env_file(env_file) if env_file else {}
    env = os.environ if environ is None else environ
    for key in KEYS:
        if key in env:
            raw[key] = env[key]
    secret = raw.get("WEBHOOK_SECRET", "")
    if len(secret) < 16:
        raise SystemExit("config: WEBHOOK_SECRET must be 16+ characters")
    mode = raw.get("MODE", "paper").lower()
    if mode not in ("paper", "live"):
        raise SystemExit("config: MODE must be paper or live")
    product = raw.get("KITE_PRODUCT", "MIS").upper()
    if product not in PRODUCTS:
        raise SystemExit("config: KITE_PRODUCT must be one of "
                         + ", ".join(PRODUCTS))
    otype = raw.get("ORDER_TYPE", "MARKET").upper()
    if otype not in ORDER_TYPES:
        raise SystemExit("config: ORDER_TYPE must be MARKET or LIMIT")
    ips = tuple(x.strip() for x in raw.get("TRUSTED_IPS", "").split(",")
                if x.strip())
    return Settings(
        secret=secret,
        mode=mode,
        kite_api_key=raw.get("KITE_API_KEY", "demo_api_key"),
        kite_access_token=raw.get("KITE_ACCESS_TOKEN",
                                  "demo_access_token_only"),
        product=product,
        order_type=otype,
        default_exchange=raw.get("DEFAULT_EXCHANGE", "NSE").upper(),
        max_qty=_int(raw, "MAX_QTY", 1),
        dup_window_s=float(_int(raw, "DUP_WINDOW_SECONDS", 60)),
        trusted_ips=ips,
        proxy_hops=_int(raw, "PROXY_HOPS", 0),
        host=raw.get("HOST", "127.0.0.1"),
        port=_int(raw, "PORT", 8000),
        capture=raw.get("CAPTURE_REQUESTS", "1") == "1",
        log_dir=raw.get("LOG_DIR", "logs"),
    )
