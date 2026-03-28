"""
Order placement logic for Binance USDT-M Futures Testnet.

This module sits between the raw HTTP client (client.py) and the CLI
(cli.py).  It converts validated user parameters into Binance API
payloads, submits them, and returns a normalised OrderResult.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger

logger = get_logger("orders")

ORDER_ENDPOINT = "/fapi/v1/order"


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class OrderResult:
    """
    Normalised representation of a Binance order response.

    Only the fields relevant for CLI output are extracted; the full raw
    response is preserved in *raw* for logging / debugging.
    """

    order_id: int
    symbol: str
    side: str
    order_type: str
    status: str
    orig_qty: str
    executed_qty: str
    avg_price: str
    price: str
    time_in_force: Optional[str]
    raw: Dict[str, Any] = field(repr=False)

    @classmethod
    def from_response(cls, data: Dict[str, Any]) -> "OrderResult":
        """Build an OrderResult from the raw Binance API response dict."""
        return cls(
            order_id=data.get("orderId", 0),
            symbol=data.get("symbol", ""),
            side=data.get("side", ""),
            order_type=data.get("type", ""),
            status=data.get("status", ""),
            orig_qty=data.get("origQty", "0"),
            executed_qty=data.get("executedQty", "0"),
            avg_price=data.get("avgPrice", "0"),
            price=data.get("price", "0"),
            time_in_force=data.get("timeInForce"),
            raw=data,
        )


# ---------------------------------------------------------------------------
# Order placement functions
# ---------------------------------------------------------------------------


def _build_base_params(symbol: str, side: str, order_type: str, quantity: str) -> Dict[str, Any]:
    return {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": quantity,
    }


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str,
) -> OrderResult:
    """
    Place a MARKET order on the futures testnet.

    Args:
        client:   Authenticated BinanceFuturesClient instance.
        symbol:   Trading pair, e.g. 'BTCUSDT'.
        side:     'BUY' or 'SELL'.
        quantity: Order size as a string (e.g. '0.001').

    Returns:
        Normalised OrderResult.
    """
    params = _build_base_params(symbol, side, "MARKET", quantity)
    logger.info(
        "Placing MARKET order — symbol=%s side=%s qty=%s",
        symbol, side, quantity,
    )
    response = client.post(ORDER_ENDPOINT, params)
    result = OrderResult.from_response(response)
    logger.info(
        "MARKET order placed — orderId=%s status=%s executedQty=%s avgPrice=%s",
        result.order_id, result.status, result.executed_qty, result.avg_price,
    )
    return result


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str,
    price: str,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Place a LIMIT order on the futures testnet.

    Args:
        client:         Authenticated BinanceFuturesClient instance.
        symbol:         Trading pair, e.g. 'BTCUSDT'.
        side:           'BUY' or 'SELL'.
        quantity:       Order size as a string.
        price:          Limit price as a string.
        time_in_force:  'GTC' (default), 'IOC', or 'FOK'.

    Returns:
        Normalised OrderResult.
    """
    params = _build_base_params(symbol, side, "LIMIT", quantity)
    params["price"] = price
    params["timeInForce"] = time_in_force

    logger.info(
        "Placing LIMIT order — symbol=%s side=%s qty=%s price=%s tif=%s",
        symbol, side, quantity, price, time_in_force,
    )
    response = client.post(ORDER_ENDPOINT, params)
    result = OrderResult.from_response(response)
    logger.info(
        "LIMIT order placed — orderId=%s status=%s executedQty=%s price=%s",
        result.order_id, result.status, result.executed_qty, result.price,
    )
    return result


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str,
    stop_price: str,
) -> OrderResult:
    """
    Place a STOP_MARKET (bonus) order on the futures testnet.

    A STOP_MARKET order triggers a market order when the mark price
    reaches *stop_price*.

    Args:
        client:      Authenticated BinanceFuturesClient instance.
        symbol:      Trading pair, e.g. 'BTCUSDT'.
        side:        'BUY' or 'SELL'.
        quantity:    Order size as a string.
        stop_price:  Trigger price as a string.

    Returns:
        Normalised OrderResult.
    """
    params = _build_base_params(symbol, side, "STOP_MARKET", quantity)
    params["stopPrice"] = stop_price
    params["closePosition"] = "false"

    logger.info(
        "Placing STOP_MARKET order — symbol=%s side=%s qty=%s stopPrice=%s",
        symbol, side, quantity, stop_price,
    )
    response = client.post(ORDER_ENDPOINT, params)
    result = OrderResult.from_response(response)
    logger.info(
        "STOP_MARKET order placed — orderId=%s status=%s stopPrice=%s",
        result.order_id, result.status, stop_price,
    )
    return result


# ---------------------------------------------------------------------------
# Dispatch helper (used by CLI)
# ---------------------------------------------------------------------------


def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Route to the correct placement function based on *order_type*.

    Args:
        client:         Authenticated BinanceFuturesClient.
        symbol:         Trading pair.
        side:           'BUY' or 'SELL'.
        order_type:     'MARKET', 'LIMIT', or 'STOP_MARKET'.
        quantity:       Order size.
        price:          Required for LIMIT orders.
        stop_price:     Required for STOP_MARKET orders.
        time_in_force:  For LIMIT orders (default 'GTC').

    Returns:
        Normalised OrderResult.

    Raises:
        ValueError: If required parameters for the order type are missing.
    """
    if order_type == "MARKET":
        return place_market_order(client, symbol, side, quantity)
    elif order_type == "LIMIT":
        if price is None:
            raise ValueError("price is required for LIMIT orders.")
        return place_limit_order(client, symbol, side, quantity, price, time_in_force)
    elif order_type == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("stop_price is required for STOP_MARKET orders.")
        return place_stop_market_order(client, symbol, side, quantity, stop_price)
    else:
        raise ValueError(f"Unsupported order type: {order_type}")
