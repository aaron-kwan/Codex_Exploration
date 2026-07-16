from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import requests

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str
    chat_id: str
    disable_web_page_preview: bool = True


class TelegramNotifier:
    def __init__(
        self,
        config: Optional[TelegramConfig],
        session: Optional[requests.Session] = None,
    ) -> None:
        self.config = config
        self.session = session or requests.Session()

    @classmethod
    def from_values(
        cls,
        bot_token: Optional[str],
        chat_id: Optional[str],
        disable_web_page_preview: bool = True,
    ) -> "TelegramNotifier":
        if not bot_token or not chat_id:
            return cls(None)
        return cls(
            TelegramConfig(
                bot_token=bot_token,
                chat_id=chat_id,
                disable_web_page_preview=disable_web_page_preview,
            )
        )

    @property
    def is_configured(self) -> bool:
        return self.config is not None

    def send_message(self, message: str, dry_run: bool = False) -> None:
        if dry_run:
            print(message)
            return
        if not self.config:
            raise RuntimeError(
                "Telegram is not configured. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID."
            )

        url = f"https://api.telegram.org/bot{self.config.bot_token}/sendMessage"
        response = self.session.post(
            url,
            json={
                "chat_id": self.config.chat_id,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": self.config.disable_web_page_preview,
            },
            timeout=15,
        )
        if response.status_code >= 400:
            LOGGER.error("Telegram send failed: %s", response.text)
        response.raise_for_status()

    def send_test(self, dry_run: bool = False) -> None:
        self.send_message(
            "SPY options bot Telegram test: notifications are working.",
            dry_run=dry_run,
        )
