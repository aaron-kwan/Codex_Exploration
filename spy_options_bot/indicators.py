from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class TechnicalSnapshot:
    as_of: str
    close: float
    change_pct: float
    rsi14: float
    macd: float
    macd_signal: float
    macd_hist: float
    sma20: float
    sma50: float
    sma200: float
    atr14: float
    volume_ratio: float
    support: float
    resistance: float
    score: float
    reasons: List[str]
    risks: List[str]


def compute_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    df = frame.copy()
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    volume = df["Volume"]

    df["Return"] = close.pct_change()
    df["SMA20"] = close.rolling(20, min_periods=20).mean()
    df["SMA50"] = close.rolling(50, min_periods=50).mean()
    df["SMA200"] = close.rolling(200, min_periods=200).mean()
    df["EMA12"] = close.ewm(span=12, adjust=False).mean()
    df["EMA26"] = close.ewm(span=26, adjust=False).mean()
    df["MACD"] = df["EMA12"] - df["EMA26"]
    df["MACDSignal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACDHist"] = df["MACD"] - df["MACDSignal"]
    df["RSI14"] = _rsi(close, 14)
    df["ATR14"] = _atr(high, low, close, 14)
    df["VolumeSMA20"] = volume.rolling(20, min_periods=20).mean()
    df["VolumeRatio"] = volume / df["VolumeSMA20"]

    bb_mid = close.rolling(20, min_periods=20).mean()
    bb_std = close.rolling(20, min_periods=20).std()
    df["BBMid"] = bb_mid
    df["BBUpper"] = bb_mid + (2 * bb_std)
    df["BBLower"] = bb_mid - (2 * bb_std)

    df["High20"] = high.rolling(20, min_periods=20).max()
    df["Low20"] = low.rolling(20, min_periods=20).min()
    return df


def build_technical_snapshot(indicator_frame: pd.DataFrame) -> TechnicalSnapshot:
    ready = indicator_frame.dropna(
        subset=["Close", "SMA20", "SMA50", "MACD", "MACDSignal", "RSI14", "ATR14"]
    )
    if ready.empty:
        raise ValueError("Not enough history to calculate technical indicators")

    latest = ready.iloc[-1]
    previous = ready.iloc[-2] if len(ready) > 1 else latest

    close = float(latest["Close"])
    sma20 = float(latest["SMA20"])
    sma50 = float(latest["SMA50"])
    sma200 = _safe_float(latest.get("SMA200"), fallback=sma50)
    rsi = float(latest["RSI14"])
    macd = float(latest["MACD"])
    macd_signal = float(latest["MACDSignal"])
    macd_hist = float(latest["MACDHist"])
    prev_macd_hist = float(previous["MACDHist"])
    atr = float(latest["ATR14"])
    volume_ratio = _safe_float(latest.get("VolumeRatio"), fallback=1.0)
    high20 = _safe_float(latest.get("High20"), fallback=close)
    low20 = _safe_float(latest.get("Low20"), fallback=close)
    bb_upper = _safe_float(latest.get("BBUpper"), fallback=close)
    bb_lower = _safe_float(latest.get("BBLower"), fallback=close)
    change_pct = _safe_float(latest.get("Return"), fallback=0.0) * 100

    score = 0.0
    reasons: List[str] = []
    risks: List[str] = []

    if close > sma20 > sma50:
        score += 20
        reasons.append("price is above rising short/intermediate trend")
    elif close < sma20 < sma50:
        score -= 20
        reasons.append("price is below declining short/intermediate trend")
    elif close > sma20:
        score += 8
        reasons.append("price is holding above the 20-day average")
    elif close < sma20:
        score -= 8
        reasons.append("price is below the 20-day average")

    if close > sma200 and sma50 > sma200:
        score += 15
        reasons.append("longer-term trend is constructive")
    elif close < sma200 and sma50 < sma200:
        score -= 15
        reasons.append("longer-term trend is deteriorating")
    elif close < sma200:
        score -= 8
        risks.append("price is below the 200-day average")

    if macd > macd_signal and macd_hist > prev_macd_hist:
        score += 16
        reasons.append("MACD momentum is bullish and improving")
    elif macd < macd_signal and macd_hist < prev_macd_hist:
        score -= 16
        reasons.append("MACD momentum is bearish and weakening")
    elif macd > macd_signal:
        score += 8
        reasons.append("MACD is bullish")
    elif macd < macd_signal:
        score -= 8
        reasons.append("MACD is bearish")

    if 52 <= rsi <= 68:
        score += 12
        reasons.append("RSI shows bullish momentum without extreme overbought pressure")
    elif 32 <= rsi <= 48:
        score -= 12
        reasons.append("RSI shows bearish momentum without extreme oversold pressure")
    elif rsi > 72:
        score += 4
        risks.append("RSI is stretched overbought")
    elif rsi < 28:
        score -= 4
        risks.append("RSI is stretched oversold")

    if close >= high20 * 0.995 and volume_ratio >= 1.05:
        score += 12
        reasons.append("price is pressing a 20-day high with volume confirmation")
    elif close <= low20 * 1.005 and volume_ratio >= 1.05:
        score -= 12
        reasons.append("price is pressing a 20-day low with volume confirmation")
    elif volume_ratio < 0.65:
        risks.append("volume confirmation is weak")

    if close > bb_upper:
        score += 6
        risks.append("breakout is extended above the upper Bollinger Band")
    elif close < bb_lower:
        score -= 6
        risks.append("selloff is extended below the lower Bollinger Band")

    atr_pct = atr / close if close else 0.0
    if atr_pct > 0.025:
        risks.append("realized volatility is elevated")
        score *= 0.9

    score = float(np.clip(score, -100, 100))
    as_of = str(ready.index[-1])

    return TechnicalSnapshot(
        as_of=as_of,
        close=close,
        change_pct=change_pct,
        rsi14=rsi,
        macd=macd,
        macd_signal=macd_signal,
        macd_hist=macd_hist,
        sma20=sma20,
        sma50=sma50,
        sma200=sma200,
        atr14=atr,
        volume_ratio=volume_ratio,
        support=low20,
        resistance=high20,
        score=score,
        reasons=reasons[:6],
        risks=risks[:6],
    )


def _rsi(close: pd.Series, window: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, window: int) -> pd.Series:
    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return true_range.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()


def _safe_float(value: object, fallback: float) -> float:
    try:
        number = float(value)
        if np.isnan(number) or np.isinf(number):
            return fallback
        return number
    except Exception:
        return fallback


def snapshot_to_dict(snapshot: TechnicalSnapshot) -> Dict[str, object]:
    return {
        "as_of": snapshot.as_of,
        "close": snapshot.close,
        "change_pct": snapshot.change_pct,
        "rsi14": snapshot.rsi14,
        "macd": snapshot.macd,
        "macd_signal": snapshot.macd_signal,
        "macd_hist": snapshot.macd_hist,
        "sma20": snapshot.sma20,
        "sma50": snapshot.sma50,
        "sma200": snapshot.sma200,
        "atr14": snapshot.atr14,
        "volume_ratio": snapshot.volume_ratio,
        "support": snapshot.support,
        "resistance": snapshot.resistance,
        "score": snapshot.score,
        "reasons": list(snapshot.reasons),
        "risks": list(snapshot.risks),
    }
