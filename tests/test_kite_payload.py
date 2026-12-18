import dataclasses
import urllib.parse

from hook.alert import Alert
from hook.broker import print_paper
from hook.kite import build_kite_order, to_form_body


def alert(**kw):
    a = Alert("ACC", "NSE", "buy", 1, 1234.5, "t-1")
    a.key = "3f2a9c1e"
    return dataclasses.replace(a, **kw)


def test_market_form_matches_kite_docs_example(settings):
    req = build_kite_order(alert(), settings)
    assert req.form == {
        "tradingsymbol": "ACC", "exchange": "NSE",
        "transaction_type": "BUY", "order_type": "MARKET",
        "quantity": "1", "product": "MIS", "validity": "DAY",
        "market_protection": "-1", "tag": "tv3f2a9c1e"}


def test_limit_has_price_and_no_market_protection(settings):
    s = dataclasses.replace(settings, order_type="LIMIT")
    form = build_kite_order(alert(), s).form
    assert form["price"] == "1234.5"
    assert "market_protection" not in form


def test_headers_and_url_exact(settings):
    req = build_kite_order(alert(), settings)
    assert req.url == "https://api.kite.trade/orders/regular"
    assert req.method == "POST"
    assert req.headers == {
        "X-Kite-Version": "3",
        "Authorization": "token demo_api_key:demo_access_token_only",
        "Content-Type": "application/x-www-form-urlencoded"}


def test_tag_is_alphanumeric_and_short(settings):
    tag = build_kite_order(alert(), settings).form["tag"]
    assert tag.isalnum() and len(tag) <= 20


def test_urlencoded_body_exact(settings):
    body = to_form_body(build_kite_order(alert(), settings).form)
    assert body == ("tradingsymbol=ACC&exchange=NSE&transaction_type=BUY"
                    "&order_type=MARKET&quantity=1&product=MIS"
                    "&validity=DAY&market_protection=-1&tag=tv3f2a9c1e")
    assert urllib.parse.parse_qs(body)["quantity"] == ["1"]


def test_paper_print_masks_token(settings, capsys):
    print_paper(build_kite_order(alert(), settings))
    out = capsys.readouterr().out
    assert "token demo_api_key:****only" in out
    assert "demo_access_token_only" not in out
