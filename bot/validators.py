"""
Input validation for CLI arguments passed to the trading bot.
All validators raise ValueError with a descriptive message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional


VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}


def validate_symbol(symbol: str) -> str:
    """
    Validate and normalise a trading pair symbol.

    Rules:
    - Non-empty string
    - Alphanumeric characters only
    - Converted to upper-case

    Args:
        symbol: Raw symbol string from user input.

    Returns:
        Upper-cased symbol string.

    Raises:
        ValueError: If the symbol is empty or contains invalid characters.
    """
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol must not be empty.")
    if not symbol.isalnum():
        raise ValueError(
            f"Symbol '{symbol}' contains invalid characters. "
            "Use alphanumeric characters only (e.g. BTCUSDT)."
        )
    return symbol


def validate_side(side: str) -> str:
    """
    Validate the order side.

    Args:
        side: 'BUY' or 'SELL' (case-insensitive).

    Returns:
        Upper-cased side string.

    Raises:
        ValueError: If the value is not BUY or SELL.
    """
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Allowed values: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """
    Validate the order type.

    Args:
        order_type: 'MARKET', 'LIMIT', or 'STOP_MARKET' (case-insensitive).

    Returns:
        Upper-cased order type string.

    Raises:
        ValueError: If the value is not one of the supported types.
    """
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Allowed values: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> str:
    """
    Validate and normalise the order quantity.

    Args:
        quantity: Numeric string or float representing order size.

    Returns:
        String representation of the quantity (preserving precision).

    Raises:
        ValueError: If the value is non-numeric or not positive.
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be a positive number, got {quantity}.")
    return str(qty)


def validate_price(price: Optional[str | float], order_type: str) -> Optional[str]:
    """
    Validate the price field according to the order type.

    - LIMIT orders REQUIRE a positive price.
    - MARKET orders MUST NOT supply a price.
    - STOP_MARKET orders MUST supply a positive stop price (passed via --price).

    Args:
        price: Price value from user input, or None.
        order_type: The already-validated order type string.

    Returns:
        String representation of the price, or None for MARKET orders.

    Raises:
        ValueError: On validation failure.
    """
    order_type = order_type.upper()

    if order_type == "MARKET":
        if price is not None:
            raise ValueError("Price must not be provided for MARKET orders.")
        return None

    # LIMIT or STOP_MARKET — price is required
    if price is None:
        raise ValueError(f"Price is required for {order_type} orders (use --price).")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be a positive number, got {price}.")
    return str(p)


def validate_stop_price(stop_price: Optional[str | float], order_type: str) -> Optional[str]:
    """
    Validate the stop price (used for STOP_MARKET orders).

    Args:
        stop_price: Stop price value, or None.
        order_type: The already-validated order type string.

    Returns:
        String representation of the stop price, or None.

    Raises:
        ValueError: If required but missing/invalid.
    """
    if order_type != "STOP_MARKET":
        return None  # ignored for other types

    if stop_price is None:
        raise ValueError("--stop-price is required for STOP_MARKET orders.")

    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be positive, got {stop_price}.")
    return str(sp)
