# tradingview-webhook-to-broker

A small Flask server that receives a TradingView webhook alert, checks the
secret and every field, refuses duplicate deliveries, and prints the exact
Kite Connect place-order request it would send.

> **PAPER MODE BY DEFAULT: nothing is sent.** The live path is a disabled
> stub. See "Going live" before you touch it.

One runtime dependency (Flask). Python 3.10+. MIT.

## 1. Quick start (60 seconds)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # dummy values, edit later
python app.py                 # terminal 1: the server
python replay.py samples/tv_alert.http   # terminal 2: a sample alert
```

Terminal 1 prints the paper order. The port is 8000, not Flask's default
5000, because macOS uses 5000 for the AirPlay Receiver.

## 2. The TradingView alert message

Paste `tradingview_alert_message.txt` into the alert's **Message** box:

```json
{
  "secret": "paste-your-WEBHOOK_SECRET-here",
  "symbol": "{{ticker}}",
  "exchange": "{{exchange}}",
  "side": "{{strategy.order.action}}",
  "qty": {{strategy.order.contracts}},
  "price": {{close}},
  "id": "{{strategy.order.id}}",
  "time": "{{timenow}}"
}
```

Rule: **text values go in quotes, numbers do not.** TradingView sends
`Content-Type: application/json` only when the message is valid JSON;
otherwise it sends `text/plain`. An unquoted `{{ticker}}` makes it invalid.

| Placeholder | Gives |
|---|---|
| `{{ticker}}`, `{{exchange}}` | symbol and exchange (a delayed feed's exchange ends in `_DL` / `_DLY`) |
| `{{close}}` | the bar close |
| `{{time}}`, `{{timenow}}` | UTC time, `yyyy-MM-ddTHH:mm:ssZ` |
| `{{strategy.order.action}}` | `buy` or `sell` (lowercase), strategy alerts only |
| `{{strategy.order.contracts}}`, `{{strategy.order.id}}` | strategy alerts only |

Docs: https://www.tradingview.com/support/solutions/43000531021-how-to-use-a-variable-value-in-alert/

The secret is a random token that opens only this endpoint. It is not a
broker password or API key. TradingView's own page says not to put
credentials in the webhook body.

## 3. What the server checks, in order

| Case | HTTP | `status` |
|---|---|---|
| `TRUSTED_IPS` set and sender not in it | 403 | rejected |
| Body over 10,000 bytes | 413 | rejected |
| Content type not `application/json` or `text/plain` | 415 | rejected |
| Not valid JSON (reply gives line and column) | 400 | rejected |
| JSON is not an object | 400 | rejected |
| Secret missing or wrong (same text for both) | 401 | rejected |
| Schema errors (all listed together) | 400 | rejected |
| Same order key inside `DUP_WINDOW_SECONDS` | 200 | duplicate |
| Accepted, paper | 200 | paper_order |
| Any error after the duplicate guard | 200 | send_failed |

`GET /health` answers `{"ok": true, "mode": "paper"}`.

Why 200 for a duplicate and for `send_failed`: TradingView resends when
your server answers 500-599 (except 504), 5 s apart, up to 3 more times, so
one alert can arrive four times. It also cancels a request that takes longer
than 3 seconds. The key is saved before any order is built: missing one
order is better than placing it twice. The memory is in-process, so a
restart forgets it; that is fine for 5-second resends and it is not a ledger.

## 4. The Kite request it builds

```
POST https://api.kite.trade/orders/regular
X-Kite-Version: 3
Authorization: token demo_api_key:****only
Content-Type: application/x-www-form-urlencoded
  tradingsymbol=ACC
  exchange=NSE
  transaction_type=BUY
  order_type=MARKET
  quantity=1
  product=MIS
  validity=DAY
  market_protection=-1
  tag=tv3f2a9c1e
```

`ACC`, quantity 1, MARKET, MIS is the same example as Kite's docs. Inputs
are form-encoded, not JSON. `market_protection=-1` is Kite's own example
value for MARKET orders ("automatic market protection"); Kite's forum staff
say `0` is rejected. `tag` is at most 20 alphanumeric characters.

- Place order: https://kite.trade/docs/connect/v3/orders/
- Form-encoded inputs: https://kite.trade/docs/connect/v3/
- Error shape: https://kite.trade/docs/connect/v3/response-structure/
- Authorization header and token expiry: https://kite.trade/docs/connect/v3/user/
- Forum staff answer on `market_protection`: https://kite.trade/forum/discussion/16261/

## 5. Replay and captures

Every request is saved to `captures/<UTC time>_<status>.http` (newest 50
kept). Replay one, byte for byte:

```bash
python replay.py captures/20261218T040001Z_200.http
python replay.py samples/tv_alert.http --times 2 --delay 5   # imitate a resend
```

The files in `samples/` are **built from TradingView's documented format,
not captured from TradingView.** Captures contain your real secret. They are
git-ignored; never share them.

## 6. Self-test and tests

```bash
python selftest.py --url https://hooks.example.com/webhook   # server running
python selftest.py --only url --url http://localhost:8000/webhook
python -m pip install -r requirements-dev.txt
python -m pytest -q       # offline: a network guard blocks every non-local connection
```

`example.com` is a placeholder; use your own address.

## 7. Break it: symptom, cause, fix

| Symptom | Cause | Fix |
|---|---|---|
| 400 `not valid JSON, line 3 col 13` | unquoted text placeholder | quote `"{{ticker}}"` |
| 415 | `text/plain` read with Flask `get_json()`, or curl `-d` without a header | read the raw body; add `-H 'Content-Type: application/json'` |
| 401 | secret missing or one character off | copy it from `.env` |
| nothing arrives | URL on port 8000, localhost, private IP or IPv6 | public https URL on port 80/443; run `selftest.py --url ...` |
| second alert "duplicate" | resend or same order inside the window | expected |
| 413 | body over 10,000 bytes | shorten the message |
| 403 | `TRUSTED_IPS` is set and the sender is not listed | add the address |

## 8. Going public

TradingView cannot reach `127.0.0.1`, `localhost` or private addresses, only
ports 80 and 443 are accepted, and IPv6 is not supported for webhooks. A
hostname that resolves to a private address is not caught offline;
TradingView reports it as "IP isn't allowed".

- Recommended: a small cloud VM (the same machine whose static IP you
  register with Zerodha), with a reverse proxy (Caddy or nginx) terminating
  TLS on 443 and forwarding to `127.0.0.1:8000`. Set `PROXY_HOPS=1` if you
  also use `TRUSTED_IPS`.
- Quick real test with no account: a Cloudflare Quick Tunnel,
  `cloudflared tunnel --url http://localhost:8000`. Quick Tunnels are for
  testing and development, have no uptime guarantee, and the hostname
  changes each run. Then copy a real capture from `captures/` and replay it
  locally as often as you like.
  https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/
- TradingView sends from these addresses (for an allowlist): 52.89.214.238,
  34.212.75.30, 54.218.53.128, 52.32.178.7. Set them in `TRUSTED_IPS`.
- Webhook alerts need a paid TradingView plan and two-factor authentication.
  The alert log's "Webhook status" column shows what TradingView saw.
- https://www.tradingview.com/support/solutions/43000529348-how-to-configure-webhook-alerts/
- https://www.tradingview.com/support/solutions/43000735201-webhook-resubmission/
- https://www.tradingview.com/support/solutions/43000776894-what-do-errors-mean-when-sending-webhooks/

## 9. Going live (a stub; read all of it)

`MODE=live` is refused at startup unless **all three** are true: `MODE=live`,
real (non-dummy) `KITE_API_KEY` and `KITE_ACCESS_TOKEN`, and you edited
`LIVE_ENABLED = True` in `hook/broker.py`. The refusal is shown with dummy
keys in the video. The stub is not run in the video or in the tests (tests use
a fake opener).

- Since 1 April 2026 Kite needs a static IP registered for API order
  placement: https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/static-ip
- The access token expires at 6 AM the next day. Never expose `api_secret`
  or the access token.
- Put TLS in front, and test with LIMIT orders far from the market first.
- You are responsible for every order it sends.

## 10. Other brokers

Only `hook/kite.py` and `hook/broker.py` are broker-specific. For example,
Dhan's v2 order request is `POST https://api.dhan.co/v2/orders` with
`Content-Type: application/json`, an `access-token` header and a JSON body
(`dhanClientId`, `transactionType`, `exchangeSegment`, `productType`,
`orderType`, `validity`, `securityId`, `quantity`, `price`, ...):
https://docs.dhanhq.co/markdown/api/v2/orders/place-order.md. Check your
broker's own docs.

## 11. Going further

For a kill switch, limits and reconciliation see
[tradingview-alert-bridge](https://github.com/Abhinav25625/tradingview-alert-bridge).

## 12. Facts and sources (read 18 Dec 2026)

TradingView webhook configuration, ports, timeout, content type, 2FA and IP
list: the configure page linked above. Resends: the resubmission page.
Errors: the errors page. Placeholders: the variable-value page. Kite: the
orders, intro, response-structure and user pages linked above. Werkzeug:
https://werkzeug.palletsprojects.com/en/stable/wrappers/ (`get_json` raises
415 when the mimetype is not JSON).

## 13. Disclaimer

Education only; paper mode by default; not investment advice. Not affiliated
with TradingView or Zerodha. SEBI retail-algo rules apply to live API
trading. MIT licence, provided as is.
