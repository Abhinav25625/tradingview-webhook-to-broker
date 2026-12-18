"""The shared secret and the duplicate memory."""
from __future__ import annotations

import hashlib
import hmac
import threading
import time

from hook.alert import Reject


def check_secret(data: dict, expected: str) -> None:
    got = data.get("secret")
    if not isinstance(got, str) or not hmac.compare_digest(
            got.encode(), expected.encode()):
        raise Reject(401, "secret missing or wrong")


KEY_FIELDS = ("symbol", "exchange", "side",
              "qty", "price", "id")


def order_key(alert) -> str:
    """Same order = same key. Not the secret, not the time."""
    parts = [str(getattr(alert, f)) for f in KEY_FIELDS]
    raw = "|".join(parts).encode()
    return hashlib.sha256(raw).hexdigest()[:8]


class DuplicateGuard:
    def __init__(self, window_s=60, clock=time.monotonic):
        self.window_s = window_s
        self.clock = clock
        self.seen: dict[str, float] = {}
        self.lock = threading.Lock()

    def first_seen(self, key: str) -> float | None:
        """Seconds since first seen, or None (and remember it now)."""
        with self.lock:
            now = self.clock()
            t = self.seen.get(key)
            if t is not None and now - t < self.window_s:
                return now - t
            self.seen[key] = now
            self._forget_older_than(now - self.window_s)
            return None

    def _forget_older_than(self, cutoff: float) -> None:
        for k in [k for k, t in self.seen.items() if t < cutoff]:
            del self.seen[k]
