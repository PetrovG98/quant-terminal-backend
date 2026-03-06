"""
Probability & Risk Asymmetry Model.
Combines Technical Analysis signals + NLP Sentiment to produce
a unified probability of upward/downward movement.

ZERO hallucinations: every number is derived from real TA + real sentiment.
If any component is missing, confidence degrades - never fabricates.
"""

import logging
from datetime import datetime, timezone

from app.models.schemas import (
    ProbabilityResult,
    SentimentLabel,
    SentimentSummary,
    SignalType,
    TechnicalSignal,
)

logger = logging.getLogger(__name__)

# Weights for the combined model
TA_WEIGHT = 0.55
SENTIMENT_WEIGHT = 0.45


def calculate_probability(
    symbol: str,
    technical: TechnicalSignal,
    sentiment: SentimentSummary,
) -> ProbabilityResult:
    """
    Combine technical signal + sentiment into a probability estimate.

    Logic:
    - Technical score is normalized from [-6, +6] to [-1, +1]
    - Sentiment composite is already [-1, +1]
    - Combined = TA_WEIGHT * ta_normalized + SENTIMENT_WEIGHT * sentiment_composite
    - Probability_up = (combined + 1) / 2  (maps [-1,1] to [0,1])
    - Probability_down = 1 - probability_up
    """
    # Normalize technical score to [-1, 1]
    max_ta_score = 6
    ta_normalized = max(min(technical.score / max_ta_score, 1.0), -1.0)

    # Sentiment composite is already [-1, 1]
    sent_score = sentiment.composite_score

    # Weighted combination
    combined = (TA_WEIGHT * ta_normalized) + (SENTIMENT_WEIGHT * sent_score)
    combined = max(min(combined, 1.0), -1.0)

    # Map to probabilities
    prob_up = round((combined + 1) / 2, 4)
    prob_down = round(1 - prob_up, 4)

    # Risk asymmetry assessment
    risk_asymmetry = _assess_risk_asymmetry(prob_up, technical, sentiment)

    # Confidence level based on data quality
    confidence = _assess_confidence(technical, sentiment)

    # Reasons combining both signals
    reasons = list(technical.reasons)
    reasons.append(
        f"Sentiment: {sentiment.label.value} "
        f"({sentiment.articles_analyzed} articles, "
        f"composite={sentiment.composite_score:+.2f})"
    )

    if sentiment.bullish_count > sentiment.bearish_count:
        reasons.append(
            f"News bias: {sentiment.bullish_count} bullish vs "
            f"{sentiment.bearish_count} bearish headlines"
        )
    elif sentiment.bearish_count > sentiment.bullish_count:
        reasons.append(
            f"News bias: {sentiment.bearish_count} bearish vs "
            f"{sentiment.bullish_count} bullish headlines"
        )

    # Data sources used
    data_sources = ["yfinance (OHLCV)", "pandas-ta (indicators)"]
    if sentiment.articles_analyzed > 0:
        data_sources.append("GNews API (headlines)")
        data_sources.append("FinBERT (NLP classification)")

    return ProbabilityResult(
        symbol=symbol,
        timestamp=datetime.now(timezone.utc).isoformat(),
        probability_up=prob_up,
        probability_down=prob_down,
        technical_signal=technical.signal,
        technical_strength=technical.strength,
        sentiment_label=sentiment.label,
        sentiment_score=sent_score,
        combined_score=round(combined, 4),
        risk_asymmetry=risk_asymmetry,
        confidence_level=confidence,
        reasons=reasons,
        data_sources=data_sources,
    )


def _assess_risk_asymmetry(
    prob_up: float,
    technical: TechnicalSignal,
    sentiment: SentimentSummary,
) -> str:
    """
    Evaluate if the setup has favorable risk/reward asymmetry.
    Confluence of signals = higher asymmetry.
    """
    ta_bullish = technical.signal in (SignalType.BUY, SignalType.STRONG_BUY)
    ta_bearish = technical.signal in (SignalType.SELL, SignalType.STRONG_SELL)
    sent_bullish = sentiment.label == SentimentLabel.BULLISH
    sent_bearish = sentiment.label == SentimentLabel.BEARISH

    # Strong confluence
    if ta_bullish and sent_bullish and prob_up > 0.65:
        return "HIGH ASYMMETRY BULLISH - TA and sentiment in strong confluence"
    if ta_bearish and sent_bearish and prob_up < 0.35:
        return "HIGH ASYMMETRY BEARISH - TA and sentiment in strong confluence"

    # Moderate confluence
    if ta_bullish and sent_bullish:
        return "MODERATE ASYMMETRY BULLISH - Partial confluence"
    if ta_bearish and sent_bearish:
        return "MODERATE ASYMMETRY BEARISH - Partial confluence"

    # Divergence (TA says one thing, sentiment says another)
    if (ta_bullish and sent_bearish) or (ta_bearish and sent_bullish):
        return "DIVERGENCE - TA and sentiment conflicting, exercise caution"

    return "NEUTRAL - No clear asymmetry, insufficient edge"


def _assess_confidence(
    technical: TechnicalSignal,
    sentiment: SentimentSummary,
) -> str:
    """Assess confidence level based on data quality and signal strength."""
    ta_strength = technical.strength
    articles = sentiment.articles_analyzed
    avg_conf = sentiment.avg_confidence

    score = 0.0

    # TA strength contribution
    if ta_strength >= 0.6:
        score += 0.4
    elif ta_strength >= 0.3:
        score += 0.2

    # Sentiment data quality
    if articles >= 8 and avg_conf >= 0.7:
        score += 0.4
    elif articles >= 5 and avg_conf >= 0.5:
        score += 0.25
    elif articles >= 3:
        score += 0.1

    # Number of TA reasons (more confluent signals = higher confidence)
    if len(technical.reasons) >= 4:
        score += 0.2
    elif len(technical.reasons) >= 2:
        score += 0.1

    if score >= 0.7:
        return "HIGH"
    elif score >= 0.4:
        return "MODERATE"
    else:
        return "LOW"
