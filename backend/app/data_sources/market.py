"""Best-effort live Indian market data.

The public Yahoo Finance endpoints are used as an *unofficial, delayed* data
source for NSE/BSE symbols. Every network call is bounded by a timeout and the
caller always receives a provenance-labelled result or ``None`` - this module
never invents a quote. When the network or upstream is unavailable the API
layer falls back to the disclosed synthetic demo snapshot.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from math import isfinite
from typing import Any

import httpx

from ..config import LIVE_MARKET_DATA, MARKET_CACHE_TTL, MARKET_HTTP_TIMEOUT

log = logging.getLogger("nexvest.market")

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
SEARCH_URL = "https://query1.finance.yahoo.com/v1/finance/search"
USER_AGENT = "Mozilla/5.0 (compatible; NexVestResearchDemo/1.0)"
INDEX_SYMBOLS: tuple[tuple[str, str], ...] = (
    ("^NSEI", "NIFTY 50"),
    ("^BSESN", "SENSEX"),
    ("^NSEBANK", "BANK NIFTY"),
)
PROVENANCE = "Unofficial delayed public data · Yahoo Finance · not an NSE/BSE feed"

_cache: dict[str, tuple[float, Any]] = {}
_locks: dict[str, asyncio.Lock] = {}
MAX_CACHE_ENTRIES = 512
_last_success: str | None = None
_last_error: str | None = None
_live_symbols_seen: set[str] = set()


def status() -> dict:
    """Synchronous provider status for the health endpoint."""
    return {
        "enabled": LIVE_MARKET_DATA,
        "provider": "yahoo_finance_public",
        "mode": "unofficial_delayed" if LIVE_MARKET_DATA else "disabled",
        "last_success": _last_success,
        "last_error": _last_error,
        "cached_symbols": sorted(_live_symbols_seen),
    }


def _cache_get(key: str, ttl: int) -> Any | None:
    entry = _cache.get(key)
    if entry and time.monotonic() - entry[0] < ttl:
        return entry[1]
    return None


def _cache_put(key: str, value: Any) -> None:
    _cache[key] = (time.monotonic(), value)
    if len(_cache) > MAX_CACHE_ENTRIES:
        _prune_cache()


def _prune_cache() -> None:
    """Drop expired entries (and idle locks) so a long session stays bounded."""
    now = time.monotonic()
    max_age = MARKET_CACHE_TTL * 10  # the longest per-key TTL in this module
    for key in [key for key, (stamp, _) in _cache.items() if now - stamp > max_age]:
        _cache.pop(key, None)
    for key, lock in list(_locks.items()):
        if key not in _cache and not lock.locked():
            _locks.pop(key, None)


async def _get_json(url: str, params: dict) -> dict:
    """Single seam for HTTP access so tests can replace it deterministically."""
    async with httpx.AsyncClient(timeout=httpx.Timeout(MARKET_HTTP_TIMEOUT, connect=MARKET_HTTP_TIMEOUT)) as client:
        response = await client.get(url, params=params, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        response.raise_for_status()
        return response.json()


async def _cached(key: str, ttl: int, loader):
    cached = _cache_get(key, ttl)
    if cached is not None:
        return cached
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        cached = _cache_get(key, ttl)
        if cached is not None:
            return cached
        value = await loader()
        if value is not None:
            _cache_put(key, value)
        return value


def _closes(result: dict) -> list[float]:
    quote = (result.get("indicators") or {}).get("quote") or [{}]
    closes = []
    for value in quote[0].get("close") or []:
        if value is None:
            continue
        price = float(value)
        if isfinite(price):
            closes.append(round(price, 4))
    return closes


async def fetch_chart(symbol: str, range_: str = "1d", interval: str = "1d") -> dict | None:
    """Fetch one chart window. Returns ``None`` when disabled or unreachable."""
    global _last_success, _last_error
    if not LIVE_MARKET_DATA:
        return None

    async def load():
        try:
            payload = await _get_json(CHART_URL.format(symbol=symbol), {"range": range_, "interval": interval})
            result = (payload.get("chart") or {}).get("result") or []
            if not result:
                return None
            chart = result[0]
            meta = chart.get("meta") or {}
            history = _closes(chart)
            price = meta.get("regularMarketPrice")
            if price is None and history:
                price = history[-1]
            if price is None or not isfinite(float(price)):
                return None
            previous = meta.get("chartPreviousClose") or meta.get("previousClose")
            if range_ != "1d" and len(history) >= 2:
                # For multi-day windows the meta previous close is the start of
                # the window; the last two daily closes give the real day change.
                previous = history[-2]
            change_pct = round((price - previous) / previous * 100, 2) if previous else None
            return {
                "symbol": meta.get("symbol") or symbol,
                "name": meta.get("shortName") or meta.get("symbol") or symbol,
                "price": round(float(price), 2),
                "previous_close": round(float(previous), 2) if previous else None,
                "change_pct": change_pct,
                "currency": meta.get("currency", "INR"),
                "exchange": meta.get("fullExchangeName") or meta.get("exchangeName"),
                "market_state": meta.get("marketState"),
                "history": history,
                "as_of": datetime.fromtimestamp(meta.get("regularMarketTime") or time.time(), tz=timezone.utc).isoformat(),
                "provenance": PROVENANCE,
                "data_mode": "live_delayed",
            }
        except Exception as exc:  # network, JSON, upstream shape - all non-fatal
            _last_error = f"{type(exc).__name__}: {exc}"
            log.warning("Live quote unavailable for %s: %s", symbol, _last_error)
            return None

    value = await _cached(f"chart:{symbol}:{range_}:{interval}", MARKET_CACHE_TTL, load)
    if value:
        _last_success = datetime.now(timezone.utc).isoformat()
        _last_error = None
        _live_symbols_seen.add(value["symbol"])
    return value


async def fetch_indices() -> list[dict]:
    """Live index quotes, in display order. Missing entries are omitted."""
    if not LIVE_MARKET_DATA:
        return []
    results = await asyncio.gather(*(fetch_chart(symbol, range_="1mo") for symbol, _ in INDEX_SYMBOLS))
    rows = []
    for (symbol, name), quote in zip(INDEX_SYMBOLS, results, strict=True):
        if quote:
            # `value` mirrors the demo snapshot shape so the UI can render live
            # and fallback rows with the same component.
            rows.append({**quote, "symbol": symbol, "name": name, "value": quote["price"]})
    return rows


async def fetch_history(symbol: str, range_: str = "1y") -> dict | None:
    """Daily closes for a symbol, used by the forecast and research packet."""
    return await fetch_chart(symbol, range_=range_)


async def search_companies(query: str, limit: int = 8) -> list[dict]:
    """Resolve Indian equity symbols from a free-text company name."""
    if not LIVE_MARKET_DATA or not query.strip():
        return []

    async def load():
        try:
            payload = await _get_json(SEARCH_URL, {"q": query, "quotesCount": limit, "newsCount": 0, "listsCount": 0})
        except Exception as exc:
            log.warning("Live company search unavailable: %s", exc)
            return None
        rows = []
        for quote in payload.get("quotes") or []:
            if quote.get("quoteType") != "EQUITY" or quote.get("exchange") not in {"NSI", "BSE"}:
                continue
            rows.append({
                "symbol": quote.get("symbol"),
                "name": quote.get("shortname") or quote.get("longname") or quote.get("symbol"),
                "exchange": "NSE" if quote.get("exchange") == "NSI" else "BSE",
            })
        return rows

    return (await _cached(f"search:{query.lower()}:{limit}", MARKET_CACHE_TTL * 10, load)) or []


def cached_price(symbol: str) -> float | None:
    """Latest cached price for a symbol, for synchronous portfolio marking."""
    for key, (_, value) in _cache.items():
        if key.startswith(f"chart:{symbol}:") and isinstance(value, dict):
            return value.get("price")
    return None
