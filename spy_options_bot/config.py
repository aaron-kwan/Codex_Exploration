from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Iterable, List, Optional

from dotenv import load_dotenv

DEFAULT_RSS_FEEDS = [
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=SPY&region=US&lang=en-US",
    (
        "https://news.google.com/rss/search?"
        "q=SPY%20OR%20S%26P%20500%20OR%20Federal%20Reserve%20OR%20inflation%20OR%20Treasury%20yields"
        "&hl=en-US&gl=US&ceid=US:en"
    ),
]


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _get_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return float(value)


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return int(value)


def _get_list(name: str, default: Iterable[str]) -> List[str]:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return list(default)
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class BotConfig:
    symbol: str = "SPY"
    history_period: str = "1y"
    history_interval: str = "1d"
    check_interval_minutes: int = 60
    timezone: str = "America/New_York"

    call_threshold: float = 35.0
    put_threshold: float = -35.0
    technical_weight: float = 0.7
    news_weight: float = 0.3
    min_abs_score_to_alert: float = 35.0

    min_dte: int = 7
    max_dte: int = 45
    max_option_candidates: int = 3
    min_open_interest: int = 250
    min_volume: int = 25
    max_spread_pct: float = 0.18
    max_ask: float = 20.0
    call_min_moneyness: float = -0.01
    call_max_moneyness: float = 0.05
    put_min_moneyness: float = -0.05
    put_max_moneyness: float = 0.01

    max_news_items: int = 30
    news_lookback_hours: int = 36
    newsapi_key: Optional[str] = None
    news_rss_feeds: List[str] = field(default_factory=lambda: list(DEFAULT_RSS_FEEDS))

    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    telegram_disable_web_page_preview: bool = True

    log_level: str = "INFO"

    @classmethod
    def from_env(cls, env_file: Optional[str] = ".env") -> "BotConfig":
        if env_file:
            load_dotenv(env_file)
        else:
            load_dotenv()

        technical_weight = _get_float("SPYBOT_TECHNICAL_WEIGHT", 0.7)
        news_weight = _get_float("SPYBOT_NEWS_WEIGHT", 0.3)
        total_weight = technical_weight + news_weight
        if total_weight <= 0:
            technical_weight = 0.7
            news_weight = 0.3
        else:
            technical_weight = technical_weight / total_weight
            news_weight = news_weight / total_weight

        return cls(
            symbol=os.getenv("SPYBOT_SYMBOL", "SPY").strip().upper(),
            history_period=os.getenv("SPYBOT_HISTORY_PERIOD", "1y").strip(),
            history_interval=os.getenv("SPYBOT_HISTORY_INTERVAL", "1d").strip(),
            check_interval_minutes=_get_int("SPYBOT_CHECK_INTERVAL_MINUTES", 60),
            timezone=os.getenv("SPYBOT_TIMEZONE", "America/New_York").strip(),
            call_threshold=_get_float("SPYBOT_CALL_THRESHOLD", 35.0),
            put_threshold=_get_float("SPYBOT_PUT_THRESHOLD", -35.0),
            technical_weight=technical_weight,
            news_weight=news_weight,
            min_abs_score_to_alert=_get_float("SPYBOT_MIN_ABS_SCORE_TO_ALERT", 35.0),
            min_dte=_get_int("SPYBOT_MIN_DTE", 7),
            max_dte=_get_int("SPYBOT_MAX_DTE", 45),
            max_option_candidates=_get_int("SPYBOT_MAX_OPTION_CANDIDATES", 3),
            min_open_interest=_get_int("SPYBOT_MIN_OPEN_INTEREST", 250),
            min_volume=_get_int("SPYBOT_MIN_VOLUME", 25),
            max_spread_pct=_get_float("SPYBOT_MAX_SPREAD_PCT", 0.18),
            max_ask=_get_float("SPYBOT_MAX_ASK", 20.0),
            call_min_moneyness=_get_float("SPYBOT_CALL_MIN_MONEYNESS", -0.01),
            call_max_moneyness=_get_float("SPYBOT_CALL_MAX_MONEYNESS", 0.05),
            put_min_moneyness=_get_float("SPYBOT_PUT_MIN_MONEYNESS", -0.05),
            put_max_moneyness=_get_float("SPYBOT_PUT_MAX_MONEYNESS", 0.01),
            max_news_items=_get_int("SPYBOT_MAX_NEWS_ITEMS", 30),
            news_lookback_hours=_get_int("SPYBOT_NEWS_LOOKBACK_HOURS", 36),
            newsapi_key=os.getenv("NEWSAPI_KEY") or None,
            news_rss_feeds=_get_list("NEWS_RSS_FEEDS", DEFAULT_RSS_FEEDS),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID") or None,
            telegram_disable_web_page_preview=_get_bool("TELEGRAM_DISABLE_WEB_PAGE_PREVIEW", True),
            log_level=os.getenv("SPYBOT_LOG_LEVEL", "INFO").strip().upper(),
        )
