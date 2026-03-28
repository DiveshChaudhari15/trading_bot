"""
Binance Futures Testnet REST API client.

Wraps raw HTTP communication with the Binance USDT-M Futures Testnet,
handles HMAC-SHA256 request signing, and maps HTTP / API errors to
custom exceptions.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5_000  # milliseconds


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx HTTP response or an API error code."""

    def __init__(self, status_code: int, code: int, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message} (HTTP {status_code})")


class BinanceNetworkError(Exception):
    """Raised when a network-level failure occurs (timeout, connection error, etc.)."""


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class BinanceFuturesClient:
    """
    Minimal authenticated client for the Binance USDT-M Futures Testnet.

    Usage::

        client = BinanceFuturesClient(api_key="...", api_secret="...")
        resp = client.post("/fapi/v1/order", params={...})

    All requests are automatically signed.  The caller is responsible for
    building the correct parameter dict; this class only handles transport,
    signing, and error normalisation.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = 10,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be non-empty strings.")

        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient initialised (base_url=%s)", self._base_url)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Add timestamp, recvWindow, and HMAC-SHA256 signature to *params*."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """
        Parse the HTTP response and raise on error.

        Returns:
            Parsed JSON dict.

        Raises:
            BinanceAPIError: For non-2xx status or Binance error codes.
        """
        logger.debug(
            "HTTP %s %s → %d",
            response.request.method,
            response.url,
            response.status_code,
        )
        try:
            data: Dict[str, Any] = response.json()
        except ValueError:
            logger.error("Non-JSON response body: %s", response.text[:500])
            response.raise_for_status()
            return {}

        if not response.ok:
            code = data.get("code", response.status_code)
            msg = data.get("msg", response.text)
            logger.error("Binance API error — code=%s msg=%s", code, msg)
            raise BinanceAPIError(response.status_code, code, msg)

        # Binance sometimes returns 200 with a negative code in the body
        if isinstance(data, dict) and data.get("code", 0) < 0:
            raise BinanceAPIError(200, data["code"], data.get("msg", "Unknown error"))

        return data

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = True,
    ) -> Dict[str, Any]:
        """
        Low-level request dispatcher.

        Args:
            method:   HTTP method ('GET', 'POST', 'DELETE').
            endpoint: API path, e.g. '/fapi/v1/order'.
            params:   Query / body parameters.
            signed:   Whether to add timestamp + HMAC signature.

        Returns:
            Parsed response dict.

        Raises:
            BinanceNetworkError: On connection/timeout failure.
            BinanceAPIError:     On API-level error.
        """
        params = dict(params or {})
        if signed:
            params = self._sign(params)

        url = f"{self._base_url}{endpoint}"
        logger.info("→ %s %s  params=%s", method, endpoint, {k: v for k, v in params.items() if k != "signature"})

        try:
            if method == "GET":
                response = self._session.get(url, params=params, timeout=self._timeout)
            elif method == "POST":
                response = self._session.post(url, data=params, timeout=self._timeout)
            elif method == "DELETE":
                response = self._session.delete(url, params=params, timeout=self._timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, url)
            raise BinanceNetworkError(f"Request timed out ({self._timeout}s): {exc}") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s %s — %s", method, url, exc)
            raise BinanceNetworkError(f"Connection failed: {exc}") from exc

        result = self._handle_response(response)
        logger.info("← %s %s  status=%s", method, endpoint, response.status_code)
        logger.debug("Response body: %s", result)
        return result

    # ------------------------------------------------------------------
    # Public convenience methods
    # ------------------------------------------------------------------

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None, signed: bool = True) -> Dict[str, Any]:
        return self._request("GET", endpoint, params, signed)

    def post(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._request("POST", endpoint, params)

    def delete(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._request("DELETE", endpoint, params)

    def ping(self) -> bool:
        """Return True if the Testnet API is reachable."""
        try:
            self.get("/fapi/v1/ping", signed=False)
            return True
        except (BinanceAPIError, BinanceNetworkError):
            return False
