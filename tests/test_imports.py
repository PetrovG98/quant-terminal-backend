"""
Smoke tests: verify all modules import correctly and schemas validate.
These tests do NOT call external APIs - they validate code structure.
"""

import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_config_imports():
    from app.config import TRACKED_ASSETS, PRICE_REFRESH
    assert isinstance(TRACKED_ASSETS, dict)
    assert len(TRACKED_ASSETS) >= 4
    assert "BTC" in TRACKED_ASSETS
    assert "SP500" in TRACKED_ASSETS
    assert "GOLD" in TRACKED_ASSETS
    assert "NASDAQ" in TRACKED_ASSETS
    assert PRICE_REFRESH > 0
    print("[PASS] config imports OK")


def test_schema_validation():
    from app.models.schemas import (
        AssetPrice,
        TechnicalIndicators,
        TechnicalSignal,
        SentimentSummary,
        ProbabilityResult,
        SignalType,
        SentimentLabel,
    )

    # AssetPrice
    price = AssetPrice(
        symbol="BTC",
        name="Bitcoin",
        price=67000.0,
        change_percent=2.5,
        source="test",
    )
    assert price.symbol == "BTC"
    assert price.price == 67000.0

    # TechnicalIndicators
    indicators = TechnicalIndicators(rsi_14=55.0, macd_histogram=0.002)
    assert indicators.rsi_14 == 55.0
    assert indicators.sma_20 is None  # Optional field

    # TechnicalSignal
    signal = TechnicalSignal(
        symbol="BTC",
        signal=SignalType.BUY,
        strength=0.5,
        score=2,
        indicators=indicators,
        reasons=["RSI neutral", "MACD bullish"],
    )
    assert signal.signal == SignalType.BUY
    assert 0 <= signal.strength <= 1

    # SentimentSummary
    sentiment = SentimentSummary(
        symbol="BTC",
        articles_analyzed=10,
        bullish_count=6,
        bearish_count=2,
        neutral_count=2,
        avg_confidence=0.85,
        composite_score=0.35,
        label=SentimentLabel.BULLISH,
    )
    assert sentiment.composite_score == 0.35
    assert -1 <= sentiment.composite_score <= 1

    # ProbabilityResult
    prob = ProbabilityResult(
        symbol="BTC",
        timestamp="2026-03-06T00:00:00Z",
        probability_up=0.65,
        probability_down=0.35,
        technical_signal=SignalType.BUY,
        technical_strength=0.5,
        sentiment_label=SentimentLabel.BULLISH,
        sentiment_score=0.35,
        combined_score=0.3,
        risk_asymmetry="MODERATE ASYMMETRY BULLISH",
        confidence_level="MODERATE",
    )
    assert prob.probability_up + prob.probability_down == 1.0
    assert 0 <= prob.probability_up <= 1

    print("[PASS] schema validation OK")


def test_probability_model_logic():
    from app.models.schemas import (
        TechnicalIndicators,
        TechnicalSignal,
        SentimentSummary,
        SignalType,
        SentimentLabel,
    )
    from app.services.probability_model import calculate_probability

    indicators = TechnicalIndicators(rsi_14=35.0, macd_histogram=0.001)
    technical = TechnicalSignal(
        symbol="BTC",
        signal=SignalType.BUY,
        strength=0.5,
        score=2,
        indicators=indicators,
        reasons=["RSI approaching oversold", "Bullish MACD"],
    )
    sentiment = SentimentSummary(
        symbol="BTC",
        articles_analyzed=8,
        bullish_count=5,
        bearish_count=1,
        neutral_count=2,
        avg_confidence=0.82,
        composite_score=0.4,
        label=SentimentLabel.BULLISH,
    )

    result = calculate_probability("BTC", technical, sentiment)

    # With bullish TA + bullish sentiment, probability_up should be > 0.5
    assert result.probability_up > 0.5
    assert result.probability_down < 0.5
    assert abs(result.probability_up + result.probability_down - 1.0) < 0.001
    assert "BULLISH" in result.risk_asymmetry
    assert len(result.reasons) > 0
    assert len(result.data_sources) > 0

    print("[PASS] probability model logic OK")


def test_ta_signal_generation():
    from app.models.schemas import TechnicalIndicators, SignalType
    from app.services.technical_analysis import generate_signal

    # Bullish setup
    bullish_ind = TechnicalIndicators(
        rsi_14=28.0,
        macd_histogram=0.005,
        sma_20=100.0,
        bb_lower=95.0,
        bb_upper=110.0,
        momentum_5=3.5,
    )
    signal = generate_signal("TEST", bullish_ind, current_price=105.0)
    assert signal.score > 0
    assert signal.signal in (SignalType.BUY, SignalType.STRONG_BUY)

    # Bearish setup
    bearish_ind = TechnicalIndicators(
        rsi_14=75.0,
        macd_histogram=-0.005,
        sma_20=110.0,
        bb_lower=95.0,
        bb_upper=110.0,
        momentum_5=-4.0,
    )
    signal = generate_signal("TEST", bearish_ind, current_price=100.0)
    assert signal.score < 0
    assert signal.signal in (SignalType.SELL, SignalType.STRONG_SELL)

    print("[PASS] TA signal generation OK")


def test_service_imports():
    """Verify all service modules import without errors."""
    from app.services import market_data
    from app.services import technical_analysis
    from app.services import sentiment_engine
    from app.services import probability_model
    print("[PASS] all service modules import OK")


def test_route_imports():
    """Verify all route modules import without errors."""
    from app.routes import api
    from app.routes import websocket
    print("[PASS] all route modules import OK")


def test_main_app_creation():
    """Verify FastAPI app can be created."""
    from app.main import app
    assert app.title == "Quant Terminal API"
    print("[PASS] FastAPI app creation OK")


if __name__ == "__main__":
    test_config_imports()
    test_schema_validation()
    test_probability_model_logic()
    test_ta_signal_generation()
    test_service_imports()
    test_route_imports()
    test_main_app_creation()
    print("\n" + "=" * 40)
    print("  ALL TESTS PASSED")
    print("=" * 40)
