"""python app.py: start the paper-mode webhook server."""
from werkzeug.serving import make_server

from hook.broker import check_live_allowed
from hook.config import load_settings
from hook.server import create_app


def main() -> None:
    s = load_settings()
    check_live_allowed(s)
    mode = "PAPER (nothing is sent)" if s.mode == "paper" else "LIVE"
    print(f"tradingview-webhook-to-broker   MODE: {mode}")
    print(f"Listening on http://{s.host}:{s.port}/webhook")
    print("TradingView needs a public https URL on port 443"
          ' -> README "Going public"')
    print(f"Captures: {s.capture_dir}/   Log: {s.log_dir}/requests.jsonl",
          flush=True)
    server = make_server(s.host, s.port, create_app(s), threaded=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
