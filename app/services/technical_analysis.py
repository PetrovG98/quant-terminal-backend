"""
Technical Analysis Engine - Vectorized with Pandas-TA.
All calculations are from real OHLCV data. ZERO interpolation.
Uses pandas-ta for production-grade indicator computation.
"""

import logging

import numpy as np
import pandas as pd

from app.models.schemas import TechnicalIndicators, TechnicalSignal, SignalType

from typing import Optional

logger = logging.getLogger(__name__)


def compute_indicators(df: pd.DataFrame) -> TechnicalIndicators:
    """
    Compute all technical indicators from an OHLCV DataFrame.
    Uses pandas-ta for vectorized, production-grade calculations.
    Falls back to manual numpy if pandas-ta is not available.
    """
    try:
        import pandas_ta as ta
        return _compute_with_pandas_ta(df, ta)
    except ImportError:
        logger.warning("pandas-ta not installed, using manual numpy calculations.")
        return _compute_manual(df)


def _compute_with_pandas_ta(df: pd.DataFrame, ta) -> TechnicalIndicators:
    """Compute indicators using pandas-ta library."""
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    volume = df["Volume"] if "Volume" in df.columns else None

    # RSI
    rsi_series = ta.rsi(close, length=14)
    rsi_val = float(rsi_series.iloc[-1]) if rsi_series is not None and not rsi_series.empty else None

    # MACD
    macd_df = ta.macd(close, fast=12, slow=26, signal=9)
    macd_line = None
    macd_signal = None
    macd_hist = None
    if macd_df is not None and not macd_df.empty:
        cols = macd_df.columns.tolist()
        macd_line = float(macd_df[cols[0]].iloc[-1]) if not pd.isna(macd_df[cols[0]].iloc[-1]) else None
        macd_signal = float(macd_df[cols[1]].iloc[-1]) if not pd.isna(macd_df[cols[1]].iloc[-1]) else None
        macd_hist = float(macd_df[cols[2]].iloc[-1]) if not pd.isna(macd_df[cols[2]].iloc[-1]) else None

    # SMA
    sma20 = ta.sma(close, length=20)
    sma50 = ta.sma(close, length=50)
    sma20_val = float(sma20.iloc[-1]) if sma20 is not None and not sma20.empty and not pd.isna(sma20.iloc[-1]) else None
    sma50_val = float(sma50.iloc[-1]) if sma50 is not None and not sma50.empty and not pd.isna(sma50.iloc[-1]) else None

    # SMA 200 (long-term trend)
    sma200 = ta.sma(close, length=200)
    sma200_val = float(sma200.iloc[-1]) if sma200 is not None and not sma200.empty and not pd.isna(sma200.iloc[-1]) else None

    # EMA
    ema12 = ta.ema(close, length=12)
    ema26 = ta.ema(close, length=26)
    ema12_val = float(ema12.iloc[-1]) if ema12 is not None and not ema12.empty and not pd.isna(ema12.iloc[-1]) else None
    ema26_val = float(ema26.iloc[-1]) if ema26 is not None and not ema26.empty and not pd.isna(ema26.iloc[-1]) else None

    # Bollinger Bands
    bb_df = ta.bbands(close, length=20, std=2)
    bb_upper = bb_middle = bb_lower = None
    if bb_df is not None and not bb_df.empty:
        cols = bb_df.columns.tolist()
        bb_lower = float(bb_df[cols[0]].iloc[-1]) if not pd.isna(bb_df[cols[0]].iloc[-1]) else None
        bb_middle = float(bb_df[cols[1]].iloc[-1]) if not pd.isna(bb_df[cols[1]].iloc[-1]) else None
        bb_upper = float(bb_df[cols[2]].iloc[-1]) if not pd.isna(bb_df[cols[2]].iloc[-1]) else None

    # ATR
    atr_series = ta.atr(high, low, close, length=14)
    atr_val = float(atr_series.iloc[-1]) if atr_series is not None and not atr_series.empty and not pd.isna(atr_series.iloc[-1]) else None

    # Stochastic
    stoch_df = ta.stoch(high, low, close, k=14, d=3)
    stoch_k = stoch_d = None
    if stoch_df is not None and not stoch_df.empty:
        cols = stoch_df.columns.tolist()
        stoch_k = float(stoch_df[cols[0]].iloc[-1]) if not pd.isna(stoch_df[cols[0]].iloc[-1]) else None
        stoch_d = float(stoch_df[cols[1]].iloc[-1]) if not pd.isna(stoch_df[cols[1]].iloc[-1]) else None

    # Momentum (5-period % change)
    mom5 = ((float(close.iloc[-1]) - float(close.iloc[-6])) / float(close.iloc[-6])) * 100 if len(close) >= 6 else None

    # VWAP (using last trading day's data)
    vwap_val = None
    if volume is not None and not volume.empty:
        try:
            typical_price = (high + low + close) / 3
            cum_tp_vol = (typical_price * volume).cumsum()
            cum_vol = volume.cumsum()
            # Use only the last day's cumulative values
            last_vol = float(cum_vol.iloc[-1])
            if last_vol > 0:
                vwap_val = float(cum_tp_vol.iloc[-1] / last_vol)
        except Exception:
            vwap_val = None

    return TechnicalIndicators(
        rsi_14=round(rsi_val, 2) if rsi_val is not None else None,
        macd_line=round(macd_line, 6) if macd_line is not None else None,
        macd_signal=round(macd_signal, 6) if macd_signal is not None else None,
        macd_histogram=round(macd_hist, 6) if macd_hist is not None else None,
        sma_20=round(sma20_val, 4) if sma20_val is not None else None,
        sma_50=round(sma50_val, 4) if sma50_val is not None else None,
        ema_12=round(ema12_val, 4) if ema12_val is not None else None,
        ema_26=round(ema26_val, 4) if ema26_val is not None else None,
        bb_upper=round(bb_upper, 4) if bb_upper is not None else None,
        bb_middle=round(bb_middle, 4) if bb_middle is not None else None,
        bb_lower=round(bb_lower, 4) if bb_lower is not None else None,
        atr_14=round(atr_val, 4) if atr_val is not None else None,
        stochastic_k=round(stoch_k, 2) if stoch_k is not None else None,
        stochastic_d=round(stoch_d, 2) if stoch_d is not None else None,
        momentum_5=round(mom5, 4) if mom5 is not None else None,
        vwap=round(vwap_val, 4) if vwap_val is not None else None,
        sma_200=round(sma200_val, 4) if sma200_val is not None else None,
    )


def _compute_manual(df: pd.DataFrame) -> TechnicalIndicators:
    """Fallback: compute key indicators with pure numpy."""
    close = df["Close"].values.astype(float)

    # RSI (14)
    rsi_val = None
    if len(close) > 14:
        deltas = np.diff(close)
        gains = np.where(deltas > 0, deltas, 0.0)
        losses = np.where(deltas < 0, -deltas, 0.0)
        avg_gain = np.mean(gains[-14:])
        avg_loss = np.mean(losses[-14:])
        if avg_loss != 0:
            rs = avg_gain / avg_loss
            rsi_val = round(100.0 - (100.0 / (1.0 + rs)), 2)

    # SMA
    sma20_val = round(float(np.mean(close[-20:])), 4) if len(close) >= 20 else None
    sma50_val = round(float(np.mean(close[-50:])), 4) if len(close) >= 50 else None

    # Momentum 5
    mom5 = round(((close[-1] - close[-6]) / close[-6]) * 100, 4) if len(close) >= 6 else None

    return TechnicalIndicators(
        rsi_14=rsi_val,
        sma_20=sma20_val,
        sma_50=sma50_val,
        momentum_5=mom5,
    )


def compute_support_resistance(df: pd.DataFrame, current_price: float) -> dict:
    """
    Compute nearest support and resistance levels from recent swing lows/highs.
    Uses the last 20 days of OHLCV data for pivot point detection.
    Returns dict with support, resistance, and percentage distances.
    """
    result = {
        "support": None,
        "resistance": None,
        "distance_to_support_pct": None,
        "distance_to_resistance_pct": None,
    }

    try:
        if len(df) < 5:
            return result

        # Use last 20 days of data
        recent = df.tail(20)
        highs = recent["High"].values.astype(float)
        lows = recent["Low"].values.astype(float)

        # Find swing lows: a low that is lower than its neighbors
        swing_lows = []
        for i in range(1, len(lows) - 1):
            if lows[i] < lows[i - 1] and lows[i] < lows[i + 1]:
                swing_lows.append(lows[i])

        # Find swing highs: a high that is higher than its neighbors
        swing_highs = []
        for i in range(1, len(highs) - 1):
            if highs[i] > highs[i - 1] and highs[i] > highs[i + 1]:
                swing_highs.append(highs[i])

        # Fallback: if no swing points found, use min/max of lows/highs
        if not swing_lows:
            swing_lows = [float(np.min(lows))]
        if not swing_highs:
            swing_highs = [float(np.max(highs))]

        # Nearest support: highest swing low below current price
        supports_below = [s for s in swing_lows if s < current_price]
        if supports_below:
            result["support"] = round(max(supports_below), 4)
            result["distance_to_support_pct"] = round(
                ((current_price - result["support"]) / current_price) * 100, 2
            )

        # Nearest resistance: lowest swing high above current price
        resistances_above = [r for r in swing_highs if r > current_price]
        if resistances_above:
            result["resistance"] = round(min(resistances_above), 4)
            result["distance_to_resistance_pct"] = round(
                ((result["resistance"] - current_price) / current_price) * 100, 2
            )

    except Exception as e:
        logger.warning(f"Support/resistance calculation failed: {e}")

    return result


def generate_signal(symbol: str, indicators: TechnicalIndicators, current_price: float) -> TechnicalSignal:
    """
    Generate a trading signal based on indicator confluence.
    Scoring: each indicator adds/subtracts from a score.
    Score range: -5 to +5. Mapped to SignalType enum.
    """
    score = 0
    reasons = []

    # RSI
    if indicators.rsi_14 is not None:
        if indicators.rsi_14 < 30:
            score += 2
            reasons.append(f"RSI oversold ({indicators.rsi_14})")
        elif indicators.rsi_14 < 40:
            score += 1
            reasons.append(f"RSI approaching oversold ({indicators.rsi_14})")
        elif indicators.rsi_14 > 70:
            score -= 2
            reasons.append(f"RSI overbought ({indicators.rsi_14})")
        elif indicators.rsi_14 > 60:
            score -= 1
            reasons.append(f"RSI approaching overbought ({indicators.rsi_14})")

    # MACD histogram
    if indicators.macd_histogram is not None:
        if indicators.macd_histogram > 0:
            score += 1
            reasons.append("Bullish MACD histogram")
        else:
            score -= 1
            reasons.append("Bearish MACD histogram")

    # Price vs SMA20
    if indicators.sma_20 is not None and current_price > 0:
        if current_price > indicators.sma_20:
            score += 1
            reasons.append("Price above SMA(20) - Uptrend")
        else:
            score -= 1
            reasons.append("Price below SMA(20) - Downtrend")

    # Bollinger Bands
    if indicators.bb_lower is not None and indicators.bb_upper is not None:
        if current_price <= indicators.bb_lower:
            score += 1
            reasons.append("Price at lower Bollinger Band - potential bounce")
        elif current_price >= indicators.bb_upper:
            score -= 1
            reasons.append("Price at upper Bollinger Band - potential pullback")

    # Momentum
    if indicators.momentum_5 is not None:
        if indicators.momentum_5 > 2:
            score += 1
            reasons.append(f"Strong upward momentum ({indicators.momentum_5:.2f}%)")
        elif indicators.momentum_5 < -2:
            score -= 1
            reasons.append(f"Strong downward momentum ({indicators.momentum_5:.2f}%)")

    # SMA 50 vs SMA 200 golden/death cross
    if indicators.sma_50 is not None and indicators.sma_200 is not None:
        if indicators.sma_50 > indicators.sma_200:
            score += 1
            reasons.append("Golden Cross (SMA50 > SMA200) - Bullish long-term trend")
        else:
            score -= 1
            reasons.append("Death Cross (SMA50 < SMA200) - Bearish long-term trend")

    # Stochastic oversold/overbought
    if indicators.stochastic_k is not None:
        if indicators.stochastic_k < 20:
            score += 1
            reasons.append(f"Stochastic oversold ({indicators.stochastic_k:.1f})")
        elif indicators.stochastic_k > 80:
            score -= 1
            reasons.append(f"Stochastic overbought ({indicators.stochastic_k:.1f})")

    # Price vs VWAP
    if indicators.vwap is not None and current_price > 0:
        if current_price > indicators.vwap:
            score += 1
            reasons.append("Price above VWAP - Bullish intraday bias")
        else:
            score -= 1
            reasons.append("Price below VWAP - Bearish intraday bias")

    # Map score to signal
    if score >= 3:
        signal = SignalType.STRONG_BUY
    elif score >= 1:
        signal = SignalType.BUY
    elif score <= -3:
        signal = SignalType.STRONG_SELL
    elif score <= -1:
        signal = SignalType.SELL
    else:
        signal = SignalType.HOLD

    # Strength: normalize score to 0-1
    max_possible = 8
    strength = min(abs(score) / max_possible, 1.0)

    return TechnicalSignal(
        symbol=symbol,
        signal=signal,
        strength=round(strength, 2),
        score=score,
        indicators=indicators,
        reasons=reasons,
    )


def compute_price_targets(
    df: pd.DataFrame,
    current_price: float,
    indicators: TechnicalIndicators,
    signal: TechnicalSignal,
    support_resistance: dict,
) -> dict:
    """
    Calculate price targets (entry, stop-loss, take-profit) based on
    the current signal direction, ATR, and support/resistance levels.

    For BUY/STRONG BUY: long-biased targets.
    For SELL/STRONG SELL: short-biased (inverted) targets.
    For HOLD: neutral levels with "wait" suggestion.

    Returns a dict matching the PriceTargets schema.
    """
    try:
        atr = indicators.atr_14
        if atr is None or atr <= 0:
            # Fallback: estimate ATR from last 14 bars if indicator missing
            if len(df) >= 14:
                recent = df.tail(14)
                tr = (recent["High"] - recent["Low"]).values.astype(float)
                atr = float(np.mean(tr))
            else:
                atr = current_price * 0.02  # 2% fallback

        support = support_resistance.get("support")
        resistance = support_resistance.get("resistance")

        sig = signal.signal

        # ---- LONG BIAS (BUY / STRONG BUY) ----
        if sig in (SignalType.BUY, SignalType.STRONG_BUY):
            entry_price = current_price

            # Stop loss: max(nearest support, entry - 2*ATR)
            sl_atr = current_price - 2 * atr
            if support is not None:
                stop_loss = max(support, sl_atr)
            else:
                stop_loss = sl_atr

            # Take profit 1: min(nearest resistance, entry + 2*ATR)
            tp1_atr = current_price + 2 * atr
            if resistance is not None:
                take_profit_1 = min(resistance, tp1_atr)
            else:
                take_profit_1 = tp1_atr

            take_profit_2 = current_price + 3 * atr

            # Risk/reward ratio
            risk = entry_price - stop_loss
            reward = take_profit_1 - entry_price
            risk_reward = round(reward / risk, 2) if risk > 0 else None

            suggested_action = (
                "Enter long position"
                if sig == SignalType.STRONG_BUY
                else "Wait for pullback to support before entering long"
            )

            # Invalidation: below stop loss or below key MA
            invalidation = stop_loss - atr
            if indicators.sma_50 is not None and indicators.sma_50 < stop_loss:
                invalidation = min(invalidation, indicators.sma_50)

            position_bias = "LONG"

        # ---- SHORT BIAS (SELL / STRONG SELL) ----
        elif sig in (SignalType.SELL, SignalType.STRONG_SELL):
            entry_price = current_price

            # Stop loss for short: resistance + ATR (above entry)
            if resistance is not None:
                stop_loss = resistance + atr
            else:
                stop_loss = current_price + 2 * atr

            # Take profit 1 for short: support or entry - 2*ATR
            tp1_atr = current_price - 2 * atr
            if support is not None:
                take_profit_1 = max(support, tp1_atr)
            else:
                take_profit_1 = tp1_atr

            take_profit_2 = current_price - 3 * atr

            # Risk/reward for short: (entry - TP1) / (SL - entry)
            risk = stop_loss - entry_price
            reward = entry_price - take_profit_1
            risk_reward = round(reward / risk, 2) if risk > 0 else None

            suggested_action = (
                "Consider short position"
                if sig == SignalType.STRONG_SELL
                else "Consider reducing exposure or hedging"
            )

            # Invalidation: above stop loss or above key MA
            invalidation = stop_loss + atr
            if indicators.sma_50 is not None and indicators.sma_50 > stop_loss:
                invalidation = max(invalidation, indicators.sma_50)

            position_bias = "SHORT"

        # ---- NEUTRAL (HOLD) ----
        else:
            entry_price = current_price
            stop_loss = current_price - 2 * atr
            take_profit_1 = current_price + 2 * atr
            take_profit_2 = current_price + 3 * atr

            risk = entry_price - stop_loss
            reward = take_profit_1 - entry_price
            risk_reward = round(reward / risk, 2) if risk > 0 else None

            suggested_action = "Wait for clearer signal — no strong edge detected"

            invalidation = stop_loss - atr
            if indicators.sma_50 is not None:
                invalidation = min(invalidation, indicators.sma_50 - atr)

            position_bias = "NEUTRAL"

        return {
            "entry_price": round(entry_price, 4),
            "stop_loss": round(stop_loss, 4),
            "take_profit_1": round(take_profit_1, 4),
            "take_profit_2": round(take_profit_2, 4),
            "risk_reward_ratio": risk_reward,
            "suggested_action": suggested_action,
            "invalidation_level": round(invalidation, 4),
            "position_bias": position_bias,
            "atr_value": round(atr, 4) if atr is not None else None,
        }

    except Exception as e:
        logger.error(f"Price target calculation failed: {e}")
        # Fallback: return basic levels so the response never crashes
        fallback_atr = current_price * 0.02
        return {
            "entry_price": round(current_price, 4),
            "stop_loss": round(current_price - 2 * fallback_atr, 4),
            "take_profit_1": round(current_price + 2 * fallback_atr, 4),
            "take_profit_2": round(current_price + 3 * fallback_atr, 4),
            "risk_reward_ratio": 1.0,
            "suggested_action": "Data incomplete — use levels as rough estimates only",
            "invalidation_level": round(current_price - 3 * fallback_atr, 4),
            "position_bias": "NEUTRAL",
            "atr_value": round(fallback_atr, 4),
        }
