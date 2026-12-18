import pytest

from hook.urlcheck import check_public_url


def tags(url):
    return [(t, text.split(":")[0].split(" ")[0])
            for t, text in check_public_url(url)]


def levels(url):
    return [t for t, _ in check_public_url(url)]


def test_good_urls_pass():
    for url in ("https://hooks.example.com/webhook",
                "https://hooks.example.com:443/webhook"):
        assert set(levels(url)) == {"PASS"}


def test_port_8000_fails():
    res = check_public_url("http://hooks.example.com:8000/webhook")
    assert ("FAIL", "port 8000: TradingView only sends to 80 or 443") \
        in res


def test_localhost_fails_port_host_and_notes_http():
    res = check_public_url("http://localhost:8000/webhook")
    assert levels("http://localhost:8000/webhook").count("FAIL") == 2
    assert any(t == "FAIL" and "host localhost" in x for t, x in res)
    assert any(t == "NOTE" and "unencrypted" in x for t, x in res)


@pytest.mark.parametrize("url", ["https://192.168.1.5/webhook",
                                 "https://127.0.0.1/webhook",
                                 "https://printer.local/webhook"])
def test_private_hosts_fail(url):
    assert "FAIL" in levels(url)


def test_ipv6_fails():
    res = check_public_url("https://[2001:db8::1]/webhook")
    assert any(t == "FAIL" and "IPv6" in x for t, x in res)


def test_plain_http_on_port_80_is_only_a_note():
    res = levels("http://hooks.example.com/webhook")
    assert "FAIL" not in res and "NOTE" in res


def test_path_note():
    assert "NOTE" in levels("https://hooks.example.com/other")
