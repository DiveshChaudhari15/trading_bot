#!/usr/bin/env python3
"""
Binance Futures Testnet Trading Bot — CLI entry point.

Usage examples
--------------
# Market BUY
python cli.py --api-key KEY --api-secret SECRET \
    --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit SELL
python cli.py --api-key KEY --api-secret SECRET \
    --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 80000

# Stop-Market BUY (bonus)
python cli.py --api-key KEY --api-secret SECRET \
    --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 95000

# Credentials from environment variables (recommended)
export BINANCE_API_KEY=your_key
export BINANCE_API_SECRET=your_secret
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap

from bot.client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from bot.logging_config import setup_logging, LOG_FILE
from bot.orders import place_order, OrderResult
from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
)

# ── Colours (gracefully degraded on Windows without ANSI support) ───────────
try:
    import ctypes
    ctypes.windll.kernel32.SetConsoleMode(ctypes.windll.kernel32.GetStdHandle(-11), 7)
except Exception:
    pass

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

SEPARATOR = f"{CYAN}{'─' * 60}{RESET}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _colour(text: str, code: str) -> str:
    """Wrap *text* in an ANSI colour code if stdout is a TTY."""
    if sys.stdout.isatty():
        return f"{code}{text}{RESET}"
    return text


def _print_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
    stop_price: str | None,
) -> None:
    """Print a formatted order request summary."""
    side_colour = GREEN if side == "BUY" else RED
    print(SEPARATOR)
    print(_colour("  ORDER REQUEST SUMMARY", BOLD))
    print(SEPARATOR)
    print(f"  Symbol     : {_colour(symbol, CYAN)}")
    print(f"  Side       : {_colour(side, side_colour)}")
    print(f"  Type       : {order_type}")
    print(f"  Quantity   : {quantity}")
    if price:
        print(f"  Price      : {price}")
    if stop_price:
        print(f"  Stop Price : {stop_price}")
    print(SEPARATOR)


def _print_result(result: OrderResult) -> None:
    """Print a formatted order response."""
    status_colour = GREEN if result.status in ("FILLED", "NEW") else YELLOW
    print(_colour("  ORDER RESPONSE", BOLD))
    print(SEPARATOR)
    print(f"  Order ID     : {_colour(str(result.order_id), CYAN)}")
    print(f"  Symbol       : {result.symbol}")
    print(f"  Side         : {result.side}")
    print(f"  Type         : {result.order_type}")
    print(f"  Status       : {_colour(result.status, status_colour)}")
    print(f"  Orig Qty     : {result.orig_qty}")
    print(f"  Executed Qty : {result.executed_qty}")
    if result.order_type == "LIMIT":
        print(f"  Limit Price  : {result.price}")
    if result.avg_price and result.avg_price not in ("0", "0.00000"):
        print(f"  Avg Price    : {result.avg_price}")
    print(SEPARATOR)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=textwrap.dedent(
            """\
            Binance Futures Testnet — Order Placement CLI
            ─────────────────────────────────────────────
            Place MARKET, LIMIT, or STOP_MARKET orders on the Binance
            USDT-M Futures Testnet.

            API credentials can be supplied via --api-key / --api-secret
            or the environment variables BINANCE_API_KEY / BINANCE_API_SECRET.
            """
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """\
            examples:
              # Market buy
              python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

              # Limit sell
              python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 80000

              # Stop-market buy (bonus)
              python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 95000
            """
        ),
    )

    creds = parser.add_argument_group("credentials")
    creds.add_argument(
        "--api-key",
        default=os.environ.get("BINANCE_API_KEY"),
        help="Binance API key (or set BINANCE_API_KEY env var)",
    )
    creds.add_argument(
        "--api-secret",
        default=os.environ.get("BINANCE_API_SECRET"),
        help="Binance API secret (or set BINANCE_API_SECRET env var)",
    )

    order = parser.add_argument_group("order parameters")
    order.add_argument("--symbol",   required=True, help="Trading pair, e.g. BTCUSDT")
    order.add_argument("--side",     required=True, help="BUY or SELL")
    order.add_argument("--type",     required=True, dest="order_type", help="MARKET, LIMIT, or STOP_MARKET")
    order.add_argument("--quantity", required=True, help="Order size")
    order.add_argument("--price",    default=None,  help="Limit price (required for LIMIT orders)")
    order.add_argument("--stop-price", default=None, dest="stop_price",
                       help="Stop trigger price (required for STOP_MARKET orders)")
    order.add_argument(
        "--tif",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC)",
    )

    misc = parser.add_argument_group("misc")
    misc.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="File log level (default: INFO)",
    )
    return parser


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Configure logging first so every subsequent step is captured
    logger = setup_logging(args.log_level)
    logger.info("=== Trading Bot session started ===")
    logger.info("Log file: %s", LOG_FILE)

    # ── Credential check ────────────────────────────────────────────────────
    if not args.api_key or not args.api_secret:
        print(_colour("✗ API credentials are required.", RED))
        print("  Provide --api-key / --api-secret or set BINANCE_API_KEY / BINANCE_API_SECRET.")
        sys.exit(1)

    # ── Validate inputs ─────────────────────────────────────────────────────
    try:
        symbol     = validate_symbol(args.symbol)
        side       = validate_side(args.side)
        order_type = validate_order_type(args.order_type)
        quantity   = validate_quantity(args.quantity)
        price      = validate_price(args.price, order_type)
        stop_price = validate_stop_price(args.stop_price, order_type)
    except ValueError as exc:
        logger.error("Input validation failed: %s", exc)
        print(_colour(f"✗ Validation error: {exc}", RED))
        sys.exit(1)

    # ── Print request summary ───────────────────────────────────────────────
    _print_summary(symbol, side, order_type, quantity, price, stop_price)

    # ── Build client and connectivity check ─────────────────────────────────
    client = BinanceFuturesClient(api_key=args.api_key, api_secret=args.api_secret)
    print(f"  Checking connectivity … ", end="", flush=True)
    if not client.ping():
        print(_colour("FAILED", RED))
        print(_colour("✗ Cannot reach the Binance Testnet. Check your network.", RED))
        logger.error("Connectivity check failed.")
        sys.exit(1)
    print(_colour("OK", GREEN))

    # ── Place the order ─────────────────────────────────────────────────────
    try:
        result = place_order(
            client,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            time_in_force=args.tif,
        )
    except BinanceAPIError as exc:
        logger.error("API error while placing order: %s", exc)
        print(_colour(f"\n✗ Binance API Error [{exc.code}]: {exc.message}", RED))
        sys.exit(1)
    except BinanceNetworkError as exc:
        logger.error("Network error while placing order: %s", exc)
        print(_colour(f"\n✗ Network Error: {exc}", RED))
        sys.exit(1)
    except Exception as exc:
        logger.exception("Unexpected error: %s", exc)
        print(_colour(f"\n✗ Unexpected error: {exc}", RED))
        sys.exit(1)

    # ── Print result ────────────────────────────────────────────────────────
    _print_result(result)
    print(_colour(f"  ✓ Order placed successfully  (log → {LOG_FILE})", GREEN))
    print(SEPARATOR)
    logger.info("=== Trading Bot session ended (success) ===")


if __name__ == "__main__":
    main()
