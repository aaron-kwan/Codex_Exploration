from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, is_dataclass
from typing import Any

from .bot import SpyOptionsBot
from .config import BotConfig


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="SPY options alert bot")
    parser.add_argument("--env-file", default=".env", help="Path to .env file")
    parser.add_argument("--symbol", help="Override SPYBOT_SYMBOL")
    parser.add_argument("--log-level", help="Override SPYBOT_LOG_LEVEL")

    subparsers = parser.add_subparsers(dest="command", required=True)

    once = subparsers.add_parser("once", help="Run one analysis cycle")
    once.add_argument(
        "--dry-run",
        action="store_true",
        help="Print message instead of sending Telegram",
    )
    once.add_argument("--force", action="store_true", help="Send/print even if no threshold is hit")

    daemon = subparsers.add_parser("daemon", help="Run forever on the configured interval")
    daemon.add_argument(
        "--dry-run",
        action="store_true",
        help="Print messages instead of sending Telegram",
    )
    daemon.add_argument("--force", action="store_true", help="Send/print every cycle")

    test_telegram = subparsers.add_parser("test-telegram", help="Send a Telegram test message")
    test_telegram.add_argument(
        "--dry-run",
        action="store_true",
        help="Print test instead of sending",
    )

    subparsers.add_parser("explain-config", help="Print resolved configuration")

    args = parser.parse_args(argv)
    config = BotConfig.from_env(args.env_file)
    if args.symbol:
        config = _replace(config, symbol=args.symbol.upper())
    if args.log_level:
        config = _replace(config, log_level=args.log_level.upper())

    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    bot = SpyOptionsBot(config)

    if args.command == "once":
        bot.run_once(dry_run=args.dry_run, force=args.force)
        return 0
    if args.command == "daemon":
        bot.daemon(dry_run=args.dry_run, force=args.force)
        return 0
    if args.command == "test-telegram":
        bot.notifier.send_test(dry_run=args.dry_run)
        return 0
    if args.command == "explain-config":
        print(json.dumps(_to_jsonable(config), indent=2, sort_keys=True))
        return 0
    parser.error(f"Unknown command {args.command}")
    return 2


def _replace(config: BotConfig, **changes: Any) -> BotConfig:
    values = asdict(config)
    values.update(changes)
    return BotConfig(**values)


def _to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: _to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, list):
        return [_to_jsonable(item) for item in value]
    return value
