"""
NLP Sentiment Engine - FinBERT-based financial news analysis.
ZERO hallucinations: only classifies real headlines fetched from real sources.
If FinBERT model is unavailable, reports the error - never fakes a sentiment.
"""

import logging
import time
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.config import GNEWS_API_KEY, NEWS_QUERIES
from app.models.schemas import NewsSentiment, SentimentLabel, SentimentSummary

logger = logging.getLogger(__name__)

# Lazy-loaded model to avoid blocking startup
_classifier = None
_model_load_error: Optional[str] = None

# ── TTL caches ──────────────────────────────────────────────────
_news_cache: dict[str, tuple[float, list[dict]]] = {}       # symbol -> (expiry, articles)
_sentiment_cache: dict[str, tuple[float, SentimentSummary]] = {}  # symbol -> (expiry, summary)
NEWS_TTL = 300      # 5 min — GNews free tier has daily limits
SENTIMENT_TTL = 300 # 5 min — avoid re-running FinBERT on same headlines


def _load_finbert():
    """
    Lazy-load FinBERT model. Called once on first use.
    If torch/transformers not installed, sets error flag.
    """
    global _classifier, _model_load_error

    if _classifier is not None:
        return _classifier

    if _model_load_error is not None:
        return None

    try:
        from transformers import pipeline
        logger.info("Loading FinBERT model (first run may download ~500MB)...")
        _classifier = pipeline(
            "sentiment-analysis",
            model="ProsusAI/finbert",
            top_k=None,
            truncation=True,
            max_length=512,
        )
        logger.info("FinBERT model loaded successfully.")
        return _classifier
    except Exception as e:
        _model_load_error = str(e)
        logger.error(f"Failed to load FinBERT: {e}")
        return None


def classify_headline(headline: str) -> dict:
    """
    Classify a single headline using FinBERT.
    Returns: {"label": "Bullish"|"Bearish"|"Neutral", "confidence": 0.0-1.0, "raw_scores": {...}}
    If model is unavailable, raises RuntimeError.
    """
    classifier = _load_finbert()
    if classifier is None:
        raise RuntimeError(
            f"FinBERT model not available: {_model_load_error}. "
            "Install torch and transformers, then restart."
        )

    try:
        results = classifier(headline)
        # FinBERT returns: [{"label": "positive"/"negative"/"neutral", "score": float}]
        scores = {}
        for item in results[0]:
            scores[item["label"]] = round(item["score"], 4)

        # Map FinBERT labels to our domain labels
        label_map = {"positive": "Bullish", "negative": "Bearish", "neutral": "Neutral"}

        top = max(results[0], key=lambda x: x["score"])
        sentiment = label_map.get(top["label"], "Neutral")

        return {
            "label": sentiment,
            "confidence": round(top["score"], 4),
            "raw_scores": scores,
        }
    except Exception as e:
        logger.error(f"FinBERT classification failed for headline: {e}")
        raise


async def fetch_news_headlines(symbol: str, max_articles: int = 10) -> list[dict]:
    """
    Fetch real news headlines for a symbol from GNews API.
    Uses TTL cache (NEWS_TTL) to respect GNews free-tier rate limits.
    Returns raw article dicts. Raises if API fails and no data available.
    """
    # Check cache
    now = time.time()
    if symbol in _news_cache:
        expiry, cached = _news_cache[symbol]
        if now < expiry:
            return cached

    query = NEWS_QUERIES.get(symbol)
    if not query:
        raise ValueError(f"No news query configured for symbol '{symbol}'.")

    if not GNEWS_API_KEY:
        raise ValueError(
            "GNEWS_API_KEY not set. Add it to your .env file. "
            "Get a free key at https://gnews.io/"
        )

    url = "https://gnews.io/api/v4/search"
    params = {
        "q": query,
        "lang": "en",
        "max": max_articles,
        "sortby": "publishedAt",
        "apikey": GNEWS_API_KEY,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        articles = data.get("articles", [])
        if not articles:
            raise ValueError(f"GNews returned 0 articles for query '{query}'.")

        result = [
            {
                "title": a.get("title", ""),
                "description": a.get("description", ""),
                "source": a.get("source", {}).get("name", "Unknown"),
                "url": a.get("url", ""),
                "publishedAt": a.get("publishedAt", ""),
            }
            for a in articles
            if a.get("title")
        ]

        # Store in cache
        _news_cache[symbol] = (time.time() + NEWS_TTL, result)
        return result

    except httpx.HTTPStatusError as e:
        logger.error(f"GNews API error for {symbol}: {e.response.status_code}")
        raise
    except Exception as e:
        logger.error(f"Failed to fetch news for {symbol}: {e}")
        raise


async def analyze_sentiment(symbol: str, max_articles: int = 10) -> SentimentSummary:
    """
    Full sentiment pipeline: fetch headlines -> classify with FinBERT -> aggregate.
    Uses TTL cache (SENTIMENT_TTL) to avoid re-classifying the same headlines.
    Returns a SentimentSummary with composite score.
    """
    # Check cache
    now = time.time()
    if symbol in _sentiment_cache:
        expiry, cached = _sentiment_cache[symbol]
        if now < expiry:
            return cached

    # Fetch real headlines
    articles = await fetch_news_headlines(symbol, max_articles)

    classified: list[NewsSentiment] = []
    bullish = 0
    bearish = 0
    neutral = 0
    total_confidence = 0.0

    for article in articles:
        try:
            result = classify_headline(article["title"])
            sentiment = NewsSentiment(
                headline=article["title"],
                source=article["source"],
                url=article["url"],
                published_at=article["publishedAt"],
                sentiment=SentimentLabel(result["label"]),
                confidence=result["confidence"],
                raw_scores=result["raw_scores"],
            )
            classified.append(sentiment)

            if result["label"] == "Bullish":
                bullish += 1
            elif result["label"] == "Bearish":
                bearish += 1
            else:
                neutral += 1

            total_confidence += result["confidence"]

        except Exception as e:
            logger.warning(f"Skipping article classification: {e}")
            continue

    total_analyzed = len(classified)
    if total_analyzed == 0:
        raise ValueError(f"Could not classify any articles for {symbol}.")

    avg_conf = total_confidence / total_analyzed

    # Composite score: range -1.0 (full bearish) to +1.0 (full bullish)
    # Weighted by confidence of each classification
    weighted_sum = 0.0
    for s in classified:
        if s.sentiment == SentimentLabel.BULLISH:
            weighted_sum += s.confidence
        elif s.sentiment == SentimentLabel.BEARISH:
            weighted_sum -= s.confidence

    composite = weighted_sum / total_analyzed

    # Overall label
    if composite > 0.15:
        label = SentimentLabel.BULLISH
    elif composite < -0.15:
        label = SentimentLabel.BEARISH
    else:
        label = SentimentLabel.NEUTRAL

    summary = SentimentSummary(
        symbol=symbol,
        articles_analyzed=total_analyzed,
        bullish_count=bullish,
        bearish_count=bearish,
        neutral_count=neutral,
        avg_confidence=round(avg_conf, 4),
        composite_score=round(composite, 4),
        label=label,
    )

    # Store in cache
    _sentiment_cache[symbol] = (time.time() + SENTIMENT_TTL, summary)
    return summary
