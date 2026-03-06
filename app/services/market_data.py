"""
Market Data Ingestion Service.
Fetches REAL price data from yfinance. ZERO invented data.
If an API call fails, raises an exception - never fabricates prices.

Includes TTL-based in-memory caching to reduce yfinance API load.
"""

import logging
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import yfinance as yf

from app.config import TRACKED_ASSETS
from app.models.schemas import AssetPrice

logger = logging.getLogger(__name__)

# ── In-memory TTL cache ─────────────────────────────────────────
_price_cache: dict[str, tuple[float, AssetPrice]] = {}   # symbol -> (expiry_ts, data)
_hist_cache: dict[str, tuple[float, pd.DataFrame]] = {}  # cache_key -> (expiry_ts, df)
_all_prices_cache: tuple[float, dict] = (0.0, {})        # (expiry_ts, data)

PRICE_TTL = 45       # seconds — individual asset price
HIST_TTL = 120       # seconds — historical DataFrame (TA)
ALL_PRICES_TTL = 30  # seconds — bulk /prices endpoint


def fetch_asset_price(symbol: str, period: str = "5d", interval: str = "1h") -> AssetPrice:
    """
    Fetch real price data for a tracked asset using yfinance.
    Uses TTL cache to avoid redundant API calls within PRICE_TTL seconds.
    Raises ValueError if the asset is not tracked or data is unavailable.
    """
    if symbol not in TRACKED_ASSETS:
        raise ValueError(f"Asset '{symbol}' is not in TRACKED_ASSETS config.")

    # Check cache
    now = time.time()
    if symbol in _price_cache:
        expiry, cached = _price_cache[symbol]
        if now < expiry:
            return cached

    asset_cfg = TRACKED_ASSETS[symbol]
    ticker_id = asset_cfg["yfinance"]

    try:
        ticker = yf.Ticker(ticker_id)
        hist = ticker.history(period=period, interval=interval)

        if hist.empty:
            raise ValueError(
                f"yfinance returned empty data for {ticker_id}. "
                "Market may be closed or ticker may be invalid."
            )

        current_price = float(hist["Close"].iloc[-1])

        # 24h change: compare last close to close ~24h ago
        if len(hist) >= 24:
            price_24h_ago = float(hist["Close"].iloc[-24])
        elif len(hist) >= 2:
            price_24h_ago = float(hist["Close"].iloc[0])
        else:
            price_24h_ago = current_price

        change_pct = ((current_price - price_24h_ago) / price_24h_ago) * 100 if price_24h_ago != 0 else 0.0

        # Sparkline: last 48 closes or all available
        sparkline = hist["Close"].tail(48).tolist()

        # Volume and high/low from latest day
        volume = float(hist["Volume"].iloc[-1]) if "Volume" in hist.columns else None
        high_24h = float(hist["High"].tail(24).max()) if len(hist) >= 24 else float(hist["High"].max())
        low_24h = float(hist["Low"].tail(24).min()) if len(hist) >= 24 else float(hist["Low"].min())

        result = AssetPrice(
            symbol=symbol,
            name=asset_cfg["name"],
            price=round(current_price, 4),
            change_percent=round(change_pct, 4),
            volume=volume,
            high_24h=round(high_24h, 4),
            low_24h=round(low_24h, 4),
            sparkline=[round(s, 4) for s in sparkline],
            source="yfinance",
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

        # Store in cache
        _price_cache[symbol] = (time.time() + PRICE_TTL, result)
        return result

    except Exception as e:
        logger.error(f"Failed to fetch price for {symbol} ({ticker_id}): {e}")
        raise


def fetch_historical_df(symbol: str, period: str = "3mo", interval: str = "1d") -> pd.DataFrame:
    """
    Fetch historical OHLCV DataFrame for TA calculations.
    Uses TTL cache (HIST_TTL) keyed by symbol+period+interval.
    Returns a clean pandas DataFrame with columns: Open, High, Low, Close, Volume.
    Raises if data is unavailable.
    """
    if symbol not in TRACKED_ASSETS:
        raise ValueError(f"Asset '{symbol}' is not in TRACKED_ASSETS config.")

    # Check cache
    cache_key = f"{symbol}:{period}:{interval}"
    now = time.time()
    if cache_key in _hist_cache:
        expiry, cached_df = _hist_cache[cache_key]
        if now < expiry:
            return cached_df.copy()

    ticker_id = TRACKED_ASSETS[symbol]["yfinance"]

    try:
        ticker = yf.Ticker(ticker_id)
        df = ticker.history(period=period, interval=interval)

        if df.empty:
            raise ValueError(f"No historical data returned for {ticker_id}.")

        # Keep only OHLCV columns and drop NaN rows
        required = ["Open", "High", "Low", "Close", "Volume"]
        for col in required:
            if col not in df.columns:
                raise ValueError(f"Missing column '{col}' in yfinance data for {ticker_id}.")

        df = df[required].dropna()

        if len(df) < 30:
            raise ValueError(
                f"Insufficient data for {ticker_id}: got {len(df)} rows, need at least 30."
            )

        # Store in cache
        _hist_cache[cache_key] = (time.time() + HIST_TTL, df)
        return df

    except Exception as e:
        logger.error(f"Failed to fetch historical data for {symbol}: {e}")
        raise


def fetch_all_prices() -> dict[str, AssetPrice]:
    """
    Fetch current prices for all tracked assets using parallel threads.
    Uses ALL_PRICES_TTL cache so the bulk endpoint doesn't re-fetch
    every individual symbol on rapid consecutive calls.
    ThreadPoolExecutor parallelizes yfinance calls (IO-bound) for ~5-8x speedup.
    Returns a dict of symbol -> AssetPrice. Failed assets are logged and skipped.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    global _all_prices_cache

    now = time.time()
    expiry, cached = _all_prices_cache
    if now < expiry and cached:
        return cached

    results = {}

    def _fetch_one(sym):
        return sym, fetch_asset_price(sym)

    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(_fetch_one, sym): sym for sym in TRACKED_ASSETS}
        for future in as_completed(futures):
            sym = futures[future]
            try:
                _, price_data = future.result()
                results[sym] = price_data
            except Exception as e:
                logger.warning(f"Skipping {sym}: {e}")

    if results:
        _all_prices_cache = (time.time() + ALL_PRICES_TTL, results)

    return results
