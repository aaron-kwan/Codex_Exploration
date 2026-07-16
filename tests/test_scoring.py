from __future__ import annotations

from spy_options_bot.config import BotConfig
from spy_options_bot.indicators import TechnicalSnapshot
from spy_options_bot.news import NewsSnapshot
from spy_options_bot.scoring import build_signal


def test_build_signal_call_when_scores_are_bullish() -> None:
    technical = TechnicalSnapshot(
        as_of="2026-01-01",
        close=500,
        change_pct=1,
        rsi14=60,
        macd=2,
        macd_signal=1,
        macd_hist=1,
        sma20=490,
        sma50=480,
        sma200=450,
        atr14=5,
        volume_ratio=1.2,
        support=480,
        resistance=505,
        score=70,
        reasons=["bullish"],
        risks=[],
    )
    news = NewsSnapshot(
        score=30,
        item_count=1,
        positive_count=1,
        negative_count=0,
        neutral_count=0,
        top_items=[],
        reasons=["supportive news"],
        risks=[],
        source_errors=[],
    )
    signal = build_signal("SPY", technical, news, [], [], BotConfig())

    assert signal.side == "CALL"
    assert signal.should_alert
