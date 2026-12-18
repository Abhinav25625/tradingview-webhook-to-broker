"""Read the request body and check every field of the alert."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from hook.config import Settings

JSON_TYPES = ("application/json", "text/plain")
EXCHANGES = ("NSE", "BSE", "NFO", "CDS", "BCD", "MCX")
SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9&_-]*$")


class Reject(Exception):
    def __init__(self, status: int, error):
        super().__init__(error)
        self.status = status
        self.error = error  # str | list[str]


@dataclass
class Alert:
    symbol: str
    exchange: str
    side: str
    qty: int
    price: float | None = None
    id: str = ""
    time: str = ""
    key: str = ""

    def public(self) -> dict:
        out = {"symbol": self.symbol, "exchange": self.exchange,
               "side": self.side, "qty": self.qty}
        if self.price is not None:
            out["price"] = self.price
        return out


def read_json(raw: bytes, content_type: str) -> dict:
    """TradingView sends text/plain when the
    alert message is not valid JSON."""
    mime = content_type.split(";")[0].strip().lower()
    if mime not in JSON_TYPES:
        raise Reject(415, f"content type {mime or 'missing'}:"
                     " send JSON with Content-Type: application/json")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        hint = ""
        if mime == "text/plain":
            hint = (" TradingView sent text/plain: your"
                    " alert message is not valid JSON.")
        raise Reject(400, f"not valid JSON, line {e.lineno}"
                     f" col {e.colno}: {e.msg}.{hint}")
    except UnicodeDecodeError:
        raise Reject(400, "body is not UTF-8")
    if not isinstance(data, dict):
        raise Reject(400, "JSON must be an object {...}")
    return data


def _num(v):
    ok = isinstance(v, (int, float)) and not isinstance(v, bool)
    return v if ok and v == v and abs(v) != float("inf") else None


def validate(data: dict, s: Settings) -> Alert:
    errors: list[str] = []

    symbol = data.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
        errors.append("symbol is missing")
        symbol = ""
    else:
        symbol = symbol.strip().upper()
        if len(symbol) > 40 or not SYMBOL_RE.match(symbol):
            hint = ""
            if "!" in symbol:
                hint = (" (continuous-contract tickers like"
                        " NIFTY1! need mapping)")
            errors.append(f'symbol "{symbol[:40]}" is not a Kite'
                          f" tradingsymbol{hint}")

    exchange = data.get("exchange") or s.default_exchange
    if not isinstance(exchange, str):
        errors.append("exchange must be text")
        exchange = ""
    else:
        exchange = exchange.strip().upper()
        if exchange.endswith(("_DL", "_DLY")):
            errors.append(f'exchange "{exchange}" is TradingView\'s'
                          " delayed feed name; use NSE")
        elif exchange not in EXCHANGES:
            errors.append(f'exchange "{exchange}" must be one of '
                          + ", ".join(EXCHANGES))

    side = data.get("side")
    if not isinstance(side, str):
        errors.append("side is missing")
        side = ""
    else:
        side = side.strip().lower()
        if side not in ("buy", "sell"):
            errors.append(f'side "{side}" must be buy or sell')

    qty = _num(data.get("qty"))
    if qty is None:
        errors.append("qty must be a number")
    elif isinstance(qty, float) and not qty.is_integer():
        errors.append(f"qty {qty} must be a whole number")
        qty = None
    elif qty <= 0 or qty > s.max_qty:
        errors.append(f"qty {qty} must be 1 to {s.max_qty} (MAX_QTY)")
        qty = None
    else:
        qty = int(qty)

    price = data.get("price")
    if price is None or price == "":
        price = None
        if s.order_type == "LIMIT":
            errors.append("price is required for LIMIT orders")
    elif _num(price) is None or price <= 0:
        errors.append(f"price {json.dumps(price)} must be a number above 0")
        price = None

    oid = data.get("id", "")
    oid = "" if oid is None else oid
    if not isinstance(oid, str) or len(oid) > 64:
        errors.append("id must be text up to 64 characters")
        oid = ""
    when = data.get("time", "")
    when = "" if when is None else when
    if not isinstance(when, str) or len(when) > 40:
        errors.append("time must be text up to 40 characters")
        when = ""

    if errors:
        raise Reject(400, errors)
    return Alert(symbol, exchange, side, qty, price, oid, when)
