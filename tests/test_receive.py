import json

EXPECTED = {
    "tradingsymbol": "ACC", "exchange": "NSE",
    "transaction_type": "BUY", "order_type": "MARKET",
    "quantity": "1", "product": "MIS", "validity": "DAY",
    "market_protection": "-1",
}


def post(client, body, ctype="application/json"):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return client.post("/webhook", data=raw, content_type=ctype)


def test_json_alert_gives_paper_order(client, good, capsys):
    r = post(client, good)
    j = r.get_json()
    assert r.status_code == 200 and j["status"] == "paper_order"
    assert j["sent"] is False
    form = dict(j["kite"])
    tag = form.pop("tag")
    assert form == EXPECTED
    assert tag == "tv" + j["key"]
    assert "PAPER ORDER - nothing was sent" in capsys.readouterr().out


def test_text_plain_with_valid_json_is_accepted(client, good):
    assert post(client, good, "text/plain").status_code == 200


def test_charset_is_ignored(client, good):
    r = post(client, good, "application/json; charset=utf-8")
    assert r.status_code == 200


def test_empty_body_is_400(client):
    assert post(client, b"").status_code == 400


def test_body_over_10kb_is_413(client, good):
    good["id"] = "x" * 11_000
    assert post(client, good).status_code == 413


def test_get_webhook_is_405(client):
    assert client.get("/webhook").status_code == 405


def test_health_reports_mode(client):
    assert client.get("/health").get_json() == {"ok": True,
                                                "mode": "paper"}
