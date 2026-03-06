"""
Pydantic schemas for the Quant Terminal API.
All response models enforce typed, validated data - ZERO hallucinations.
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class SignalType(str, Enum):
    STRONG_BUY = "STRONG BUY"
    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"
    STRONG_SELL = "STRONG SELL"


class SentimentLabel(str, Enum):
    BULLISH = "Bullish"
    BEARISH = "Bearish"
    NEUTRAL = "Neutral"


class AssetPrice(BaseModel):
    symbol: str
    name: str
    price: float
    change_percent: float
    volume: Optional[float] = None
    market_cap: Optional[float] = None
    high_24h: Optional[float] = None
    low_24h: Optional[float] = None
    sparkline: list[float] = Field(default_factory=list)
    source: str = "unknown"
    timestamp: str = ""


class TechnicalIndicators(BaseModel):
    rsi_14: Optional[float] = None
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    atr_14: Optional[float] = None
    stochastic_k: Optional[float] = None
    stochastic_d: Optional[float] = None
    momentum_5: Optional[float] = None
    vwap: Optional[float] = None
    sma_200: Optional[float] = None


class TechnicalSignal(BaseModel):
    symbol: str
    signal: SignalType
    strength: float = Field(ge=0.0, le=1.0)
    score: int
    indicators: TechnicalIndicators
    reasons: list[str] = Field(default_factory=list)


class NewsSentiment(BaseModel):
    headline: str
    source: str
    url: str
    published_at: str
    sentiment: SentimentLabel
    confidence: float = Field(ge=0.0, le=1.0)
    raw_scores: dict = Field(default_factory=dict)


class SentimentSummary(BaseModel):
    symbol: str
    articles_analyzed: int
    bullish_count: int
    bearish_count: int
    neutral_count: int
    avg_confidence: float
    composite_score: float = Field(ge=-1.0, le=1.0)
    label: SentimentLabel


class ProbabilityResult(BaseModel):
    symbol: str
    timestamp: str
    probability_up: float = Field(ge=0.0, le=1.0)
    probability_down: float = Field(ge=0.0, le=1.0)
    technical_signal: SignalType
    technical_strength: float
    sentiment_label: SentimentLabel
    sentiment_score: float
    combined_score: float = Field(ge=-1.0, le=1.0)
    risk_asymmetry: str
    confidence_level: str
    reasons: list[str] = Field(default_factory=list)
    data_sources: list[str] = Field(default_factory=list)


class TerminalSnapshot(BaseModel):
    """Full snapshot for one asset - sent via WebSocket."""
    symbol: str
    name: str
    price: AssetPrice
    technical: TechnicalSignal
    sentiment: SentimentSummary
    probability: ProbabilityResult


class ErrorResponse(BaseModel):
    error: str
    detail: str
    source: str
    timestamp: str


class PriceTargets(BaseModel):
    entry_price: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: float
    risk_reward_ratio: Optional[float] = None
    suggested_action: str
    invalidation_level: float
    position_bias: str  # "LONG", "SHORT", "NEUTRAL"
    atr_value: Optional[float] = None


class FullAnalysis(BaseModel):
    symbol: str
    name: str
    price: float
    change_percent: float
    volume: Optional[float] = None
    high_24h: Optional[float] = None
    low_24h: Optional[float] = None
    signal: SignalType
    strength: float
    score: int
    indicators: TechnicalIndicators
    reasons: list[str] = Field(default_factory=list)
    targets: PriceTargets
    support: Optional[float] = None
    resistance: Optional[float] = None
    distance_to_support_pct: Optional[float] = None
    distance_to_resistance_pct: Optional[float] = None
    probability_up: Optional[float] = None
    sentiment_label: Optional[str] = None
    sentiment_score: Optional[float] = None
    articles: list[dict] = Field(default_factory=list)
    timestamp: str = ""


class SignalSummary(BaseModel):
    symbol: str
    name: str
    price: float
    change_percent: float
    signal: SignalType
    strength: float
    score: int
    rsi: Optional[float] = None
    macd_histogram: Optional[float] = None
    support: Optional[float] = None
    resistance: Optional[float] = None
    vwap: Optional[float] = None
    sma_200: Optional[float] = None
    top_reason: str = ""
    probability_up: Optional[float] = None
    sparkline: list[float] = Field(default_factory=list)
    # Price targets (compact)
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit_1: Optional[float] = None
    take_profit_2: Optional[float] = None
    risk_reward_ratio: Optional[float] = None
    position_bias: Optional[str] = None
    suggested_action: Optional[str] = None
