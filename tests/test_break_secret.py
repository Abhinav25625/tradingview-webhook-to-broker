import json

from tests.conftest import SECRET


def post(client, body, **kw):
    return client.post("/webhook", data=json.dumps(body).encode(),
                       content_type="application/json", **kw)


def test_missing_and_wrong_secret_give_identical_401(client, good):
    wrong = dict(good, secret=SECRET[:-1] + "!")
    del good["secret"]
    a, b = post(client, good), post(client, wrong)
    assert a.status_code == b.status_code == 401
    assert a.get_json() == b.get_json()
    assert a.get_json()["error"] == "secret missing or wrong"


def test_secret_never_appears_in_replies_or_log(client, settings, good):
    post(client, good)
    post(client, dict(good, secret=SECRET[:-1] + "!", id="t-2"))
    r = client.post("/webhook", data=b'{"secret": "' + SECRET.encode()
                    + b'", "symbol": ACC}', content_type="text/plain")
    assert SECRET not in r.get_data(as_text=True)
    log = (__import__("pathlib").Path(settings.log_dir)
           / "requests.jsonl").read_text()
    assert SECRET not in log and "***" in log


def test_compare_digest_is_used(client, good, monkeypatch):
    import hmac
    calls = []
    real = hmac.compare_digest
    monkeypatch.setattr(hmac, "compare_digest",
                        lambda a, b: calls.append(1) or real(a, b))
    post(client, good)
    assert calls


def test_trusted_ips_block_others(make_client, good):
    c = make_client(trusted_ips=("52.89.214.238",))
    other = post(c, good, environ_base={"REMOTE_ADDR": "1.2.3.4"})
    assert other.status_code == 403
    ok = post(c, good, environ_base={"REMOTE_ADDR": "52.89.214.238"})
    assert ok.status_code == 200
