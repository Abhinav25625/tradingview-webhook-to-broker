import json

import pytest


def post(client, body):
    return client.post("/webhook", data=json.dumps(body).encode(),
                       content_type="application/json")


def errors(client, body):
    r = post(client, body)
    assert r.status_code == 400
    return r.get_json()["errors"]


def test_all_missing_fields_reported_together(client, good):
    e = errors(client, {"secret": good["secret"]})
    assert len(e) >= 3


@pytest.mark.parametrize("side", ["buy", "BUY", "Sell"])
def test_side_ok(make_client, good, side):
    good.update(side=side, id=f"id-{side}")
    assert post(make_client(), good).status_code == 200


def test_side_long_rejected(client, good):
    good["side"] = "long"
    assert 'side "long" must be buy or sell' in errors(client, good)


@pytest.mark.parametrize("qty", [0, -1, 1.5, "abc", 2])
def test_bad_qty(client, good, qty):
    good["qty"] = qty
    assert any("qty" in e for e in errors(client, good))


def test_whole_float_qty_ok(client, good):
    good["qty"] = 1.0
    assert post(client, good).status_code == 200


@pytest.mark.parametrize("price", [0, -5, "abc", True])
def test_bad_price(client, good, price):
    good["price"] = price
    assert any("price" in e for e in errors(client, good))


@pytest.mark.parametrize("price", [float("inf"), float("nan")])
def test_non_finite_price_rejected(client, good, price):
    good["price"] = price  # json.loads accepts Infinity / NaN
    assert any("price" in e for e in errors(client, good))


def test_limit_needs_price(make_client, good):
    del good["price"]
    c = make_client(order_type="LIMIT")
    r = post(c, good)
    assert r.status_code == 400
    assert any("price is required" in e for e in r.get_json()["errors"])


def test_continuous_ticker_gets_mapping_hint(client, good):
    good["symbol"] = "NIFTY1!"
    assert any("need mapping" in e for e in errors(client, good))


def test_delayed_exchange_name_rejected(client, good):
    good["exchange"] = "NSE_DL"
    assert any("delayed feed" in e for e in errors(client, good))


def test_unknown_exchange_rejected(client, good):
    good["exchange"] = "XYZ"
    assert any("exchange" in e for e in errors(client, good))
