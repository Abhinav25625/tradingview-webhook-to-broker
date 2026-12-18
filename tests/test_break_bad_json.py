BARE = (b'{\n  "secret": "x",\n  "symbol": ACC,\n'
        b'  "side": "buy"\n}')


def test_bare_word_placeholder_gives_line_and_col(client):
    r = client.post("/webhook", data=BARE, content_type="text/plain")
    err = r.get_json()["error"]
    assert r.status_code == 400
    assert "line 3 col 13" in err and "text/plain" in err


def test_curly_quotes_are_rejected(client):
    body = '{“secret”: “x”}'.encode()
    r = client.post("/webhook", data=body, content_type="text/plain")
    assert r.status_code == 400
    assert "Expecting property name" in r.get_json()["error"]


def test_json_array_is_rejected(client):
    r = client.post("/webhook", data=b"[1, 2]",
                    content_type="application/json")
    assert r.status_code == 400
    assert "must be an object" in r.get_json()["error"]
