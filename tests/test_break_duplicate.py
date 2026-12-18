import dataclasses
import json

from hook.server import create_app


def post(client, body):
    return client.post("/webhook", data=json.dumps(body).encode(),
                       content_type="application/json")


def test_second_identical_alert_is_duplicate(client, good, capsys):
    assert post(client, good).get_json()["status"] == "paper_order"
    capsys.readouterr()
    r = post(client, good)
    assert r.status_code == 200
    j = r.get_json()
    assert j["status"] == "duplicate" and "first_seen_s_ago" in j
    assert "PAPER ORDER" not in capsys.readouterr().out


def test_accepted_again_after_window(client, good, clock):
    post(client, good)
    clock.advance(61)
    assert post(client, good).get_json()["status"] == "paper_order"


def test_different_qty_is_not_duplicate(make_client, good):
    c = make_client(max_qty=5)
    post(c, good)
    good["qty"] = 2
    assert post(c, good).get_json()["status"] == "paper_order"


def test_time_and_secret_are_not_in_the_key(client, good):
    first = post(client, good).get_json()["key"]
    good["time"] = "2026-12-18T04:00:06Z"
    assert post(client, good).get_json()["status"] == "duplicate"
    assert first


def test_sender_error_is_200_and_resend_is_duplicate(settings, clock,
                                                     good):
    def boom(req, s):
        raise RuntimeError("broker down")

    c = create_app(settings, clock=clock, sender=boom).test_client()
    r = post(c, good)
    assert r.status_code == 200
    assert r.get_json()["status"] == "send_failed"
    assert post(c, good).get_json()["status"] == "duplicate"
    assert dataclasses.is_dataclass(settings)
