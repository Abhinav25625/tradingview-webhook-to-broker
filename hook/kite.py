"""Turn an alert into the Kite Connect place-order request."""
from __future__ import annotations

import urllib.parse
from dataclasses import dataclass

KITE_URL = "https://api.kite.trade/orders/regular"


@dataclass
class KiteRequest:
    method: str
    url: str
    headers: dict
    form: dict


def build_kite_order(alert, s) -> KiteRequest:
    form = {
        "tradingsymbol": alert.symbol,
        "exchange": alert.exchange,
        "transaction_type": alert.side.upper(),
        "order_type": s.order_type,
        "quantity": str(alert.qty),
        "product": s.product,
        "validity": "DAY",
    }
    if s.order_type == "MARKET":
        form["market_protection"] = "-1"  # auto
    else:
        form["price"] = str(alert.price)
    form["tag"] = f"tv{alert.key}"  # max 20 chars
    headers = {
        "X-Kite-Version": "3",
        "Authorization": f"token {s.kite_api_key}"
                         f":{s.kite_access_token}",
        "Content-Type":
            "application/x-www-form-urlencoded",
    }
    return KiteRequest("POST", KITE_URL, headers, form)


def to_form_body(form: dict) -> str:
    return urllib.parse.urlencode(form)


def mask_token(token: str) -> str:
    return "****" + token[-4:]


def masked_auth(req: KiteRequest) -> str:
    """Authorization value with the access token masked."""
    scheme, _, rest = req.headers["Authorization"].partition(" ")
    key, _, token = rest.partition(":")
    return f"{scheme} {key}:{mask_token(token)}"
