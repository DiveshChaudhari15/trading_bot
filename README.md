# Binance Futures Testnet Trading Bot

A clean, production-structured Python CLI for placing orders on the Binance USDT-M Futures **Testnet**.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST API client (auth, signing, error handling)
│   ├── orders.py          # Order placement logic + OrderResult dataclass
│   ├── validators.py      # Input validation (all inputs sanitised before touching the API)
│   └── logging_config.py  # Structured logging to file + console
├── cli.py                 # CLI entry point (argparse)
├── logs/                  # Auto-created; log files land here
├── README.md
└── requirements.txt
```

---

## Setup

### 1 — Get Testnet API credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account (no email registration required)
3. Click **API Key** → copy your Key and Secret

### 2 — Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3 — Set credentials (recommended)

```bash
export BINANCE_API_KEY=your_testnet_api_key
export BINANCE_API_SECRET=your_testnet_api_secret
```

Or pass them inline with `--api-key` / `--api-secret` on every command.

---

## How to Run

```
python cli.py [OPTIONS]
```

### Options

| Flag | Required | Description |
|---|---|---|
| `--symbol` | ✅ | Trading pair, e.g. `BTCUSDT` |
| `--side` | ✅ | `BUY` or `SELL` |
| `--type` | ✅ | `MARKET`, `LIMIT`, or `STOP_MARKET` |
| `--quantity` | ✅ | Order size (e.g. `0.001`) |
| `--price` | LIMIT only | Limit price |
| `--stop-price` | STOP_MARKET only | Trigger price |
| `--tif` | No | Time-in-force for LIMIT (`GTC`/`IOC`/`FOK`). Default: `GTC` |
| `--api-key` | If not in env | Binance API key |
| `--api-secret` | If not in env | Binance API secret |
| `--log-level` | No | File log verbosity (`DEBUG`/`INFO`/`WARNING`/`ERROR`). Default: `INFO` |

---

## Examples

### Market BUY

```bash
python cli.py \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.001
```

**Expected output:**
```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
────────────────────────────────────────────────────────────
  Checking connectivity … OK
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID     : 4071432918
  Symbol       : BTCUSDT
  Side         : BUY
  Type         : MARKET
  Status       : FILLED
  Orig Qty     : 0.001
  Executed Qty : 0.001
  Avg Price    : 86214.20
────────────────────────────────────────────────────────────
  ✓ Order placed successfully  (log → logs/trading_bot_20250328.log)
────────────────────────────────────────────────────────────
```

---

### Limit SELL

```bash
python cli.py \
  --symbol BTCUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.001 \
  --price 88000
```

---

### Stop-Market BUY *(bonus order type)*

Triggers a market BUY when the mark price reaches `95000`:

```bash
python cli.py \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP_MARKET \
  --quantity 0.001 \
  --stop-price 95000
```

---

### Debug logging

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
```

Full request/response bodies are written to the log file at DEBUG level.

---

## Logging

Log files are created in `logs/trading_bot_<YYYYMMDD>.log` automatically.

Format:
```
2025-03-28 10:12:01 | INFO     | trading_bot.orders | Placing MARKET order — symbol=BTCUSDT side=BUY qty=0.001
2025-03-28 10:12:02 | INFO     | trading_bot.orders | MARKET order placed — orderId=4071432918 status=FILLED executedQty=0.001 avgPrice=86214.20
```

- **File handler** → `INFO` and above (configurable with `--log-level`)
- **Console handler** → `WARNING` and above only (keeps terminal output clean)
- API signatures are **never** written to logs

Sample logs for a MARKET order, LIMIT order, STOP_MARKET order, and a validation error are included in `logs/trading_bot_20250328.log`.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing/invalid input | Descriptive `ValidationError` before any API call |
| Binance API error (e.g. -1121 invalid symbol) | `BinanceAPIError` — code + message printed and logged |
| Network timeout / connection refused | `BinanceNetworkError` — friendly message printed and logged |
| Unexpected exception | Logged with full traceback; clean error message to user |

---

## Assumptions

- **Testnet only** — base URL is hard-coded to `https://testnet.binancefuture.com`. Change `TESTNET_BASE_URL` in `bot/client.py` for mainnet (not recommended with real funds).
- **USDT-M Futures** — only the `/fapi/v1/order` endpoint is used. Coin-M (`dapi`) is out of scope.
- **No position management** — the bot places orders only; querying or closing positions is not implemented.
- **Minimum notional / precision** — Binance enforces pair-specific quantity/price precision filters. If an order is rejected with `-1111` or `-2019`, adjust your quantity/price decimal places accordingly (e.g. `0.001` BTC, `1` USDT price step).
- **Dependencies** — only `requests` is required (stdlib only otherwise). No Binance SDK dependency keeps the codebase transparent and auditable.

---

## Requirements

- Python 3.9+
- `requests >= 2.31.0`
