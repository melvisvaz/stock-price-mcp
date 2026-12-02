"""Stock price MCP server: no API key, no subscription.

Exposes one tool, `get_current_stock_price(ticker)`.

Data sources (both free and keyless, tried in order):
  1. Yahoo Finance public chart endpoint
  2. Stooq CSV quotes (US tickers only, used as a fallback)

Quotes are delayed (typically ~15 minutes) and intended for informational use only.
Both endpoints are unofficial; check their terms before using this beyond personal projects.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timezone
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("stock-price")

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
STOOQ_URL = "https://stooq.com/q/l/"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; stock-price-mcp/1.0)"}
TIMEOUT = httpx.Timeout(10.0)

# Letters, digits, and . - ^ = (BRK.B, BRK-B, ^GSPC, EURUSD=X, RELIANCE.NS)
TICKER_RE = re.compile(r"^[A-Za-z0-9.\-^=]{1,15}$")


class QuoteError(Exception):
    """Raised when a source cannot supply a quote."""


def _clean_ticker(ticker: str) -> str:
    symbol = (ticker or "").strip().upper()
    if not TICKER_RE.fullmatch(symbol):
        raise ValueError(
            f"Invalid ticker {ticker!r}. Use a symbol such as AAPL, MSFT, BRK-B or ^GSPC."
        )
    return symbol


async def _from_yahoo(client: httpx.AsyncClient, symbol: str) -> dict[str, Any]:
    resp = await client.get(
        YAHOO_URL.format(symbol=symbol), params={"range": "1d", "interval": "1m"}
    )
    if resp.status_code == 404:
        raise QuoteError(f"Yahoo: unknown ticker {symbol}")
    resp.raise_for_status()

    chart = resp.json().get("chart", {})
    if chart.get("error"):
        raise QuoteError(f"Yahoo: {chart['error'].get('description', 'unknown error')}")
    results = chart.get("result") or []
    if not results:
        raise QuoteError(f"Yahoo: no data for {symbol}")

    meta = results[0]["meta"]
    price = meta.get("regularMarketPrice")
    if price is None:
        raise QuoteError(f"Yahoo: no price for {symbol}")

    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    change = round(price - prev, 4) if prev else None
    change_pct = round(change / prev * 100, 2) if prev and change is not None else None
    ts = meta.get("regularMarketTime")

    return {
        "ticker": symbol,
        "name": meta.get("longName") or meta.get("shortName"),
        "price": price,
        "currency": meta.get("currency"),
        "previous_close": prev,
        "change": change,
        "change_percent": change_pct,
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName"),
        "as_of": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None,
        "source": "Yahoo Finance",
    }


async def _from_stooq(client: httpx.AsyncClient, symbol: str) -> dict[str, Any]:
    # Stooq uses lowercase with a market suffix; assume US listing if none given.
    stooq_symbol = symbol.lower() if "." in symbol else f"{symbol.lower()}.us"
    resp = await client.get(
        STOOQ_URL, params={"s": stooq_symbol, "f": "sd2t2c", "h": "", "e": "csv"}
    )
    resp.raise_for_status()

    rows = list(csv.DictReader(io.StringIO(resp.text)))
    if not rows or rows[0].get("Close") in (None, "", "N/D"):
        raise QuoteError(f"Stooq: no data for {symbol}")
    row = rows[0]

    return {
        "ticker": symbol,
        "name": None,
        "price": float(row["Close"]),
        "currency": "USD" if stooq_symbol.endswith(".us") else None,
        "previous_close": None,
        "change": None,
        "change_percent": None,
        "exchange": None,
        "as_of": f"{row.get('Date', '')} {row.get('Time', '')}".strip() or None,
        "source": "Stooq (fallback)",
    }


@mcp.tool()
async def get_current_stock_price(ticker: str) -> dict[str, Any]:
    """Get the latest stock price for a ticker symbol. Free, no API key needed.

    Args:
        ticker: Stock symbol, e.g. "AAPL", "MSFT", "BRK-B", "^GSPC", or "RELIANCE.NS".

    Returns:
        A dict with price, currency, previous close, change, percent change,
        exchange, timestamp and data source. Prices may be delayed ~15 minutes.
        On failure, returns {"error": "..."} instead of raising.
    """
    try:
        symbol = _clean_ticker(ticker)
    except ValueError as exc:
        return {"error": str(exc)}

    async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
        try:
            return await _from_yahoo(client, symbol)
        except (QuoteError, httpx.HTTPError, KeyError, ValueError) as yahoo_error:
            try:
                return await _from_stooq(client, symbol)
            except (QuoteError, httpx.HTTPError, KeyError, ValueError) as stooq_error:
                return {
                    "error": f"Could not get a price for {symbol}.",
                    "details": [f"yahoo: {yahoo_error}", f"stooq: {stooq_error}"],
                }


if __name__ == "__main__":
    mcp.run()  # stdio transport, for Claude Desktop / Claude Code / MCP Inspector
