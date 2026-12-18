import json

from flask import Flask, request


def test_form_content_type_is_415_with_the_fix(client, good):
    r = client.post("/webhook", data=json.dumps(good).encode(),
                    content_type="application/x-www-form-urlencoded")
    assert r.status_code == 415
    err = r.get_json()["error"]
    assert "send JSON with Content-Type: application/json" in err
    assert "application/x-www-form-urlencoded" in err


def test_missing_content_type_is_415(client, good):
    r = client.post("/webhook", data=json.dumps(good).encode())
    assert r.status_code == 415
    assert r.get_json()["error"].startswith("content type missing:")


def test_flask_get_json_gives_415_for_text_plain():
    app = Flask(__name__)

    @app.post("/naive")
    def naive():
        return request.get_json()

    r = app.test_client().post("/naive", data=b'{"a": 1}',
                               content_type="text/plain")
    assert r.status_code == 415
