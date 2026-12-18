import pytest

from hook.config import load_settings

SECRET = "x" * 20


def test_only_the_given_file_is_read(tmp_path):
    (tmp_path / ".env").write_text("WEBHOOK_SECRET=" + "p" * 20 + "\n")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / ".env").write_text("WEBHOOK_SECRET=" + "c" * 20 + "\n")
    s = load_settings(env_file=sub / ".env", environ={})
    assert s.secret == "c" * 20


def test_env_vars_override_file(tmp_path):
    f = tmp_path / ".env"
    f.write_text("WEBHOOK_SECRET=" + "a" * 20 + "\nMAX_QTY=1\n")
    s = load_settings(env_file=f, environ={"MAX_QTY": "3"})
    assert s.max_qty == 3 and s.secret == "a" * 20


def test_short_secret_refused():
    with pytest.raises(SystemExit):
        load_settings(env_file=None, environ={"WEBHOOK_SECRET": "short"})


def test_bad_mode_refused():
    with pytest.raises(SystemExit):
        load_settings(env_file=None, environ={
            "WEBHOOK_SECRET": SECRET, "MODE": "yolo"})


def test_defaults():
    s = load_settings(env_file=None, environ={"WEBHOOK_SECRET": SECRET})
    assert (s.mode, s.port, s.host) == ("paper", 8000, "127.0.0.1")
