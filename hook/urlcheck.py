"""Offline check of the URL you plan to paste into TradingView."""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit


def check_public_url(url: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    u = urlsplit(url)
    if u.scheme == "https":
        out.append(("PASS", "https"))
    else:
        out.append(("NOTE", "http: your secret travels "
                    "unencrypted, use https"))
    try:
        port = u.port
    except ValueError:
        port = -1
    if port in (None, 80, 443):
        shown = port or (443 if u.scheme == "https" else 80)
        out.append(("PASS", f"port {shown}"))
    else:
        out.append(("FAIL", f"port {port}: TradingView only sends"
                    " to 80 or 443"))
    host = (u.hostname or "").lower()
    ip = None
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        pass
    if ip is not None and ip.version == 6:
        out.append(("FAIL", "IPv6: TradingView doesn't support it"
                    " for webhooks"))
    elif host == "localhost" or host.endswith(".local") or (
            ip is not None and (ip.is_loopback or ip.is_private
                                or ip.is_link_local or ip.is_reserved)):
        out.append(("FAIL", f"host {host}: TradingView can't reach"
                    " your own machine"))
    elif not host:
        out.append(("FAIL", "no hostname in the URL"))
    else:
        out.append(("PASS", "hostname"))
    if not u.path.endswith("/webhook"):
        out.append(("NOTE", "path does not end in /webhook"))
    return out
