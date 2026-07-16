from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

from .config import BotConfig
from .data import MarketDataClient
from .formatting import format_telegram_message
from .indicators import TechnicalSnapshot, build_technical_snapshot, compute_indicators
from .news import NewsClient, NewsSnapshot
from .options import select_option_candidates
from .scoring import Signal, build_signal
from .telegram import TelegramNotifier

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class BotRunResult:
    signal: Signal
    technical: TechnicalSnapshot
    news: NewsSnapshot
    message: str
    sent: bool


class SpyOptionsBot:
    def __init__(
        self,
        config: BotConfig,
        market_data: Optional[MarketDataClient] = None,
        news_client: Optional[NewsClient] = None,
        notifier: Optional[TelegramNotifier] = None,
    ) -> None:
        self.config = config
        self.market_data = market_data or MarketDataClient()
        self.news_client = news_client or NewsClient(
            rss_feeds=config.news_rss_feeds,
            newsapi_key=config.newsapi_key,
            max_items=config.max_news_items,
            lookback_hours=config.news_lookback_hours,
        )
        self.notifier = notifier or TelegramNotifier.from_values(
            config.telegram_bot_token,
            config.telegram_chat_id,
            config.telegram_disable_web_page_preview,
        )

    def run_once(self, dry_run: bool = False, force: bool = False) -> BotRunResult:
        LOGGER.info("Starting analysis for %s", self.config.symbol)
        history = self.market_data.fetch_history(
            self.config.symbol,
            self.config.history_period,
            self.config.history_interval,
        )
        indicators = compute_indicators(history)
        technical = build_technical_snapshot(indicators)
        news = self.news_client.fetch(self.config.symbol)

        spot, _, chains = self.market_data.fetch_options(self.config.symbol)
        call_candidates = select_option_candidates(spot, chains, "call", self.config)
        put_candidates = select_option_candidates(spot, chains, "put", self.config)

        signal = build_signal(
            symbol=self.config.symbol,
            technical=technical,
            news=news,
            call_candidates=call_candidates,
            put_candidates=put_candidates,
            config=self.config,
            force=force,
        )
        message = format_telegram_message(signal, technical, news)
        sent = False

        if dry_run or signal.should_alert:
            self.notifier.send_message(message, dry_run=dry_run)
            sent = not dry_run
            LOGGER.info("Signal %s score %.1f sent=%s", signal.side, signal.blended_score, sent)
        else:
            LOGGER.info("No alert sent. Signal %s score %.1f", signal.side, signal.blended_score)

        return BotRunResult(
            signal=signal,
            technical=technical,
            news=news,
            message=message,
            sent=sent,
        )

    def daemon(self, dry_run: bool = False, force: bool = False) -> None:
        interval_seconds = max(60, self.config.check_interval_minutes * 60)
        LOGGER.info(
            "Daemon started for %s. Interval=%s minutes",
            self.config.symbol,
            self.config.check_interval_minutes,
        )
        while True:
            try:
                self.run_once(dry_run=dry_run, force=force)
            except KeyboardInterrupt:
                raise
            except Exception:
                LOGGER.exception("Bot run failed")
            time.sleep(interval_seconds)
