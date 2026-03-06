"""
FastAPI REST endpoints for the Quant Terminal.
All endpoints return real data or explicit errors - ZERO fabrication.

Endpoints that call sync yfinance use `def` (not `async def`)
so FastAPI runs them in a threadpool automatically.
Mixed async+sync endpoints use asyncio.to_thread() for sync parts.
"""

import asyncio
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.config import TRACKED_ASSETS, SECTORS, get_sector_symbols
from app.models.schemas import (
    AssetPrice,
    ErrorResponse,
    FullAnalysis,
    PriceTargets,
    ProbabilityResult,
    SentimentSummary,
    SignalSummary,
    TechnicalSignal,
)
from app.services.market_data import fetch_all_prices, fetch_asset_price, fetch_historical_df
from app.services.technical_analysis import (
    compute_indicators,
    compute_price_targets,
    compute_support_resistance,
    generate_signal,
)
from app.services.sentiment_engine import analyze_sentiment, classify_headline, fetch_news_headlines
from app.services.probability_model import calculate_probability

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Quant Terminal"])


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "quant-terminal-backend",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tracked_assets": list(TRACKED_ASSETS.keys()),
    }


@router.get("/sectors")
async def list_sectors():
    """Return all available sectors with their assets."""
    result = {}
    for sector_key, sector_meta in SECTORS.items():
        symbols = get_sector_symbols(sector_key)
        result[sector_key] = {
            **sector_meta,
            "symbols": symbols,
            "count": len(symbols),
            "assets": [
                {"symbol": s, "name": TRACKED_ASSETS[s]["name"], "type": TRACKED_ASSETS[s]["type"]}
                for s in symbols
            ],
        }
    return {"sectors": result, "total_assets": len(TRACKED_ASSETS)}


@router.get("/assets")
async def list_assets():
    return {
        "assets": [
            {
                "symbol": k,
                "name": v["name"],
                "type": v["type"],
                "sector": v.get("sector", ""),
                "yfinance_ticker": v["yfinance"],
            }
            for k, v in TRACKED_ASSETS.items()
        ]
    }


@router.get("/prices")
def get_all_prices():
    """Fetch current prices for all tracked assets. Sync yfinance calls."""
    try:
        prices = fetch_all_prices()
        if not prices:
            raise HTTPException(
                status_code=503,
                detail="No price data available. Market APIs may be down.",
            )
        return prices
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching all prices: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prices/{symbol}")
def get_price(symbol: str):
    """Fetch current price for a specific asset. Sync yfinance call."""
    symbol = symbol.upper()
    try:
        return fetch_asset_price(symbol)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching price for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/technical/{symbol}")
def get_technical_analysis(symbol: str):
    """Run full technical analysis. Sync yfinance + pandas-ta."""
    symbol = symbol.upper()
    try:
        df = fetch_historical_df(symbol, period="3mo", interval="1d")
        indicators = compute_indicators(df)
        current_price = float(df["Close"].iloc[-1])
        signal = generate_signal(symbol, indicators, current_price)
        return signal
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Technical analysis failed for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sentiment/{symbol}")
async def get_sentiment(symbol: str):
    """Analyze news sentiment for an asset using FinBERT."""
    symbol = symbol.upper()
    try:
        return await analyze_sentiment(symbol, max_articles=10)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Sentiment analysis failed for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/probability/{symbol}")
async def get_probability(symbol: str):
    """Full probability: TA + Sentiment. Uses to_thread for sync yfinance."""
    symbol = symbol.upper()
    errors = []

    try:
        df = await asyncio.to_thread(fetch_historical_df, symbol, "3mo", "1d")
        indicators = compute_indicators(df)
        current_price = float(df["Close"].iloc[-1])
        technical = generate_signal(symbol, indicators, current_price)
    except Exception as e:
        logger.error(f"TA failed for {symbol}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Technical analysis failed: {e}. Cannot calculate probability without TA data.",
        )

    try:
        sentiment = await analyze_sentiment(symbol, max_articles=10)
    except Exception as e:
        logger.warning(f"Sentiment unavailable for {symbol}: {e}")
        sentiment = SentimentSummary(
            symbol=symbol,
            articles_analyzed=0,
            bullish_count=0,
            bearish_count=0,
            neutral_count=0,
            avg_confidence=0.0,
            composite_score=0.0,
            label="Neutral",
        )
        errors.append(f"Sentiment unavailable: {e}")

    try:
        result = calculate_probability(symbol, technical, sentiment)
        if errors:
            result.reasons.extend([f"[WARNING] {e}" for e in errors])
            result.confidence_level = "LOW (partial data)"
        return result
    except Exception as e:
        logger.error(f"Probability calculation failed for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/snapshot/{symbol}")
async def get_full_snapshot(symbol: str):
    """Complete snapshot: price + TA + sentiment + probability."""
    symbol = symbol.upper()
    result = {}

    try:
        price = await asyncio.to_thread(fetch_asset_price, symbol)
        result["price"] = price.model_dump()
    except Exception as e:
        result["price"] = {"error": str(e)}

    technical = None
    try:
        df = await asyncio.to_thread(fetch_historical_df, symbol, "3mo", "1d")
        indicators = compute_indicators(df)
        current_price = float(df["Close"].iloc[-1])
        technical = generate_signal(symbol, indicators, current_price)
        result["technical"] = technical.model_dump()
    except Exception as e:
        result["technical"] = {"error": str(e)}

    sentiment = None
    try:
        sentiment = await analyze_sentiment(symbol, max_articles=8)
        result["sentiment"] = sentiment.model_dump()
    except Exception as e:
        result["sentiment"] = {"error": str(e)}

    if technical and sentiment:
        try:
            prob = calculate_probability(symbol, technical, sentiment)
            result["probability"] = prob.model_dump()
        except Exception as e:
            result["probability"] = {"error": str(e)}
    else:
        result["probability"] = {"error": "Cannot compute - missing TA or sentiment data"}

    result["symbol"] = symbol
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result


def _compute_signal_for_symbol(symbol: str) -> dict | None:
    """Internal helper: compute SignalSummary for one symbol. Returns dict or None."""
    asset_info = TRACKED_ASSETS.get(symbol)
    if not asset_info:
        return None
    try:
        price_data = fetch_asset_price(symbol)
        current_price = price_data.price
        change_pct = price_data.change_percent

        df = fetch_historical_df(symbol, period="3mo", interval="1d")
        indicators = compute_indicators(df)
        signal = generate_signal(symbol, indicators, current_price)
        sr = compute_support_resistance(df, current_price)

        try:
            tgt = compute_price_targets(df, current_price, indicators, signal, sr)
        except Exception:
            tgt = {}

        summary = SignalSummary(
            symbol=symbol,
            name=asset_info["name"],
            price=current_price,
            change_percent=change_pct,
            signal=signal.signal,
            strength=signal.strength,
            score=signal.score,
            rsi=indicators.rsi_14,
            macd_histogram=indicators.macd_histogram,
            support=sr.get("support"),
            resistance=sr.get("resistance"),
            vwap=indicators.vwap,
            sma_200=indicators.sma_200,
            top_reason=signal.reasons[0] if signal.reasons else "",
            sparkline=price_data.sparkline,
            entry_price=tgt.get("entry_price"),
            stop_loss=tgt.get("stop_loss"),
            take_profit_1=tgt.get("take_profit_1"),
            take_profit_2=tgt.get("take_profit_2"),
            risk_reward_ratio=tgt.get("risk_reward_ratio"),
            position_bias=tgt.get("position_bias"),
            suggested_action=tgt.get("suggested_action"),
        )
        return summary.model_dump()
    except Exception as e:
        logger.warning(f"Signal computation failed for {symbol}: {e}")
        return None


@router.get("/signals/all")
def get_all_signals(sector: str | None = None):
    """Fetch signals for tracked assets. Optional ?sector= filter. Parallelized."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    if sector:
        symbols = get_sector_symbols(sector)
        if not symbols:
            raise HTTPException(status_code=404, detail=f"Unknown sector: {sector}")
    else:
        symbols = list(TRACKED_ASSETS.keys())

    signals: dict[str, dict] = {}

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(_compute_signal_for_symbol, sym): sym for sym in symbols}
        for future in as_completed(futures):
            sym = futures[future]
            try:
                result = future.result()
                if result:
                    signals[sym] = result
            except Exception as e:
                logger.warning(f"Signal failed for {sym}: {e}")

    if not signals:
        raise HTTPException(
            status_code=503,
            detail="Could not compute signals for any asset in this sector.",
        )

    return {
        "signals": signals,
        "count": len(signals),
        "sector": sector,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/signals/sector/{sector}")
def get_sector_signals(sector: str):
    """Fetch signals for all assets in a specific sector. Parallelized."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    if sector not in SECTORS:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown sector '{sector}'. Available: {list(SECTORS.keys())}",
        )

    symbols = get_sector_symbols(sector)
    signals: dict[str, dict] = {}

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(_compute_signal_for_symbol, sym): sym for sym in symbols}
        for future in as_completed(futures):
            sym = futures[future]
            try:
                result = future.result()
                if result:
                    signals[sym] = result
            except Exception as e:
                logger.warning(f"Signal failed for {sym}: {e}")

    return {
        "signals": signals,
        "sector": sector,
        "sector_info": SECTORS[sector],
        "count": len(signals),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/analysis/{symbol}", response_model=FullAnalysis)
async def get_full_analysis(symbol: str):
    """
    Comprehensive analysis endpoint: price + TA + support/resistance +
    price targets + probability + sentiment.  Returns everything needed
    for the asset detail modal.

    Async because sentiment uses httpx; sync yfinance parts are run via
    asyncio.to_thread so the event loop is never blocked.
    """
    symbol = symbol.upper()
    errors: list[str] = []

    # ── 1. Price data (sync via thread) ────────────────────────────
    try:
        price_data = await asyncio.to_thread(fetch_asset_price, symbol)
        current_price = price_data.price
        change_pct = price_data.change_percent
        asset_name = price_data.name
    except Exception as e:
        logger.error(f"Price fetch failed for {symbol}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Cannot fetch price for {symbol}: {e}",
        )

    # ── 2. Historical data + Technical Analysis (sync via thread) ──
    try:
        df = await asyncio.to_thread(fetch_historical_df, symbol, "3mo", "1d")
        indicators = compute_indicators(df)
        signal = generate_signal(symbol, indicators, current_price)
        sr = compute_support_resistance(df, current_price)
    except Exception as e:
        logger.error(f"TA failed for {symbol}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Technical analysis failed for {symbol}: {e}",
        )

    # ── 3. Price Targets ──────────────────────────────────────────
    try:
        targets_dict = compute_price_targets(
            df, current_price, indicators, signal, sr
        )
        targets = PriceTargets(**targets_dict)
    except Exception as e:
        logger.warning(f"Price targets failed for {symbol}: {e}")
        # Fallback targets so the response still returns
        fallback_atr = current_price * 0.02
        targets = PriceTargets(
            entry_price=round(current_price, 4),
            stop_loss=round(current_price - 2 * fallback_atr, 4),
            take_profit_1=round(current_price + 2 * fallback_atr, 4),
            take_profit_2=round(current_price + 3 * fallback_atr, 4),
            risk_reward_ratio=1.0,
            suggested_action="Data incomplete — levels are rough estimates",
            invalidation_level=round(current_price - 3 * fallback_atr, 4),
            position_bias="NEUTRAL",
            atr_value=round(fallback_atr, 4),
        )
        errors.append(f"Price targets degraded: {e}")

    # ── 4. Sentiment (async — may fail, non-fatal) ────────────────
    sentiment_label: str | None = None
    sentiment_score: float | None = None
    probability_up: float | None = None
    articles_list: list[dict] = []

    try:
        sentiment = await analyze_sentiment(symbol, max_articles=10)
        sentiment_label = sentiment.label.value
        sentiment_score = sentiment.composite_score
    except Exception as e:
        logger.warning(f"Sentiment unavailable for {symbol}: {e}")
        sentiment = SentimentSummary(
            symbol=symbol,
            articles_analyzed=0,
            bullish_count=0,
            bearish_count=0,
            neutral_count=0,
            avg_confidence=0.0,
            composite_score=0.0,
            label="Neutral",
        )
        errors.append(f"Sentiment unavailable: {e}")

    # ── 5. Probability (TA + Sentiment combined) ──────────────────
    try:
        prob = calculate_probability(symbol, signal, sentiment)
        probability_up = prob.probability_up
    except Exception as e:
        logger.warning(f"Probability calculation failed for {symbol}: {e}")
        errors.append(f"Probability unavailable: {e}")

    # ── 6. News articles (best-effort, non-fatal) ─────────────────
    try:
        raw_articles = await fetch_news_headlines(symbol, max_articles=5)
        for art in raw_articles:
            try:
                cls = classify_headline(art["title"])
                articles_list.append({
                    "headline": art["title"],
                    "source": art["source"],
                    "url": art["url"],
                    "published_at": art["publishedAt"],
                    "sentiment": cls["label"],
                    "confidence": cls["confidence"],
                })
            except Exception:
                articles_list.append({
                    "headline": art["title"],
                    "source": art["source"],
                    "url": art["url"],
                    "published_at": art["publishedAt"],
                    "sentiment": "Unknown",
                    "confidence": 0.0,
                })
    except Exception as e:
        logger.warning(f"News fetch failed for {symbol}: {e}")
        errors.append(f"News unavailable: {e}")

    # ── 7. Build & return FullAnalysis ────────────────────────────
    reasons = list(signal.reasons)
    if errors:
        reasons.extend([f"[WARNING] {e}" for e in errors])

    return FullAnalysis(
        symbol=symbol,
        name=asset_name,
        price=current_price,
        change_percent=change_pct,
        volume=price_data.volume,
        high_24h=price_data.high_24h,
        low_24h=price_data.low_24h,
        signal=signal.signal,
        strength=signal.strength,
        score=signal.score,
        indicators=indicators,
        reasons=reasons,
        targets=targets,
        support=sr.get("support"),
        resistance=sr.get("resistance"),
        distance_to_support_pct=sr.get("distance_to_support_pct"),
        distance_to_resistance_pct=sr.get("distance_to_resistance_pct"),
        probability_up=probability_up,
        sentiment_label=sentiment_label,
        sentiment_score=sentiment_score,
        articles=articles_list,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/correlations/{symbol}")
def get_correlations(symbol: str):
    """
    Compute Pearson correlation between a symbol and all other tracked assets
    using 3-month daily close prices. Uses parallel thread pool for speed.
    Returns sorted by absolute correlation.
    """
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor, as_completed

    symbol = symbol.upper()
    if symbol not in TRACKED_ASSETS:
        raise HTTPException(status_code=404, detail=f"Unknown symbol: {symbol}")

    try:
        base_df = fetch_historical_df(symbol, period="3mo", interval="1d")
        base_closes = base_df["Close"]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cannot fetch data for {symbol}: {e}")

    def _calc_corr(other_sym):
        try:
            other_df = fetch_historical_df(other_sym, period="3mo", interval="1d")
            other_closes = other_df["Close"]
            common = base_closes.index.intersection(other_closes.index)
            if len(common) < 20:
                return None
            corr = float(np.corrcoef(
                base_closes.loc[common].values,
                other_closes.loc[common].values,
            )[0, 1])
            if np.isnan(corr):
                return None
            return {
                "symbol": other_sym,
                "name": TRACKED_ASSETS[other_sym]["name"],
                "sector": TRACKED_ASSETS[other_sym].get("sector", ""),
                "correlation": round(corr, 4),
            }
        except Exception:
            return None

    others = [s for s in TRACKED_ASSETS if s != symbol]
    correlations = []

    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(_calc_corr, s): s for s in others}
        for future in as_completed(futures):
            result = future.result()
            if result:
                correlations.append(result)

    correlations.sort(key=lambda x: abs(x["correlation"]), reverse=True)

    return {
        "symbol": symbol,
        "correlations": correlations,
        "count": len(correlations),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/news/{symbol}")
async def get_news_with_sentiment(symbol: str):
    """
    Fetch recent news headlines for a symbol and classify each with
    FinBERT sentiment.  Returns a list of articles with per-headline
    sentiment labels and confidence scores.
    """
    symbol = symbol.upper()

    try:
        raw_articles = await fetch_news_headlines(symbol, max_articles=10)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"News fetch failed for {symbol}: {e}")
        raise HTTPException(status_code=503, detail=f"News source unavailable: {e}")

    results: list[dict] = []
    for art in raw_articles:
        item = {
            "headline": art["title"],
            "source": art["source"],
            "url": art["url"],
            "published_at": art["publishedAt"],
            "sentiment": "Unknown",
            "confidence": 0.0,
        }
        try:
            cls = classify_headline(art["title"])
            item["sentiment"] = cls["label"]
            item["confidence"] = cls["confidence"]
        except Exception as e:
            logger.warning(f"Classification failed for headline: {e}")
        results.append(item)

    return {
        "symbol": symbol,
        "articles": results,
        "count": len(results),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
