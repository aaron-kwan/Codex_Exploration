# SPY Options Alert Bot

A Python alerting bot that analyzes SPY technicals, blends in current market/news sentiment, screens SPY option contracts, and sends Telegram notifications for bullish call setups or bearish put/short-bias setups.

This is a research and notification tool only. It does not place trades, manage orders, or provide financial advice. Options are risky; validate every signal, contract, and data point before acting.

## Features

- Pulls SPY OHLCV and options-chain data with `yfinance`
- Computes trend, momentum, volatility, volume, RSI, MACD, moving averages, ATR, and Bollinger Bands
- Reads market news from RSS feeds, Yahoo Finance news, and optional NewsAPI
- Uses a transparent keyword sentiment model for global market headlines
- Scores bullish call and bearish put/short-bias setups
- Filters option candidates by DTE, moneyness, open interest, volume, bid/ask quality, and spread
- Sends Telegram alerts with signal context, risks, and suggested contracts
- Supports one-off runs, dry runs, and a simple polling daemon

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Edit `.env` with your Telegram credentials:

```bash
TELEGRAM_BOT_TOKEN=123456:abc...
TELEGRAM_CHAT_ID=123456789
```

Run a dry analysis:

```bash
python -m spy_options_bot once --dry-run
```

Send a Telegram test:

```bash
python -m spy_options_bot test-telegram
```

Run continuously:

```bash
python -m spy_options_bot daemon
```

## Telegram Setup

1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Copy the bot token into `TELEGRAM_BOT_TOKEN`.
3. Message the bot once from Telegram.
4. Find your chat id. A simple way:

```bash
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getUpdates"
```

Copy the `chat.id` value into `TELEGRAM_CHAT_ID`.

## Configuration

Most settings can be changed through environment variables. See `.env.example` for the full list.

Important knobs:

- `SPYBOT_CALL_THRESHOLD`: blended score needed for a bullish call alert
- `SPYBOT_PUT_THRESHOLD`: blended score needed for a bearish put/short-bias alert
- `SPYBOT_NEWS_WEIGHT`: contribution of news sentiment to the blended score
- `SPYBOT_TECHNICAL_WEIGHT`: contribution of technicals to the blended score
- `SPYBOT_MIN_DTE` / `SPYBOT_MAX_DTE`: option expiration window
- `SPYBOT_MIN_OPEN_INTEREST` and `SPYBOT_MIN_VOLUME`: liquidity filters
- `NEWS_RSS_FEEDS`: comma-separated RSS feeds for current macro/global headlines
- `NEWSAPI_KEY`: optional NewsAPI key

## Example Commands

```bash
# Analyze SPY and print the Telegram-style message locally
python -m spy_options_bot once --dry-run

# Analyze a different ETF while keeping the same logic
python -m spy_options_bot once --symbol QQQ --dry-run

# Force-send the latest summary even if there is no trade setup
python -m spy_options_bot once --force

# Run every 30 minutes
SPYBOT_CHECK_INTERVAL_MINUTES=30 python -m spy_options_bot daemon
```

## Signal Philosophy

The bot favors alignment:

- Bullish call setup: constructive trend, improving momentum, supportive or neutral news, and liquid near-the-money calls
- Bearish put/short-bias setup: deteriorating trend, weak momentum, negative macro/news backdrop, and liquid near-the-money puts

It penalizes mixed signals, stretched RSI conditions, wide option spreads, low open interest, and stale or missing data.

## Notes

- Market/news feeds can fail or lag. The bot reports degraded inputs instead of pretending certainty.
- Yahoo Finance option Greeks are not consistently available, so contract selection uses moneyness, DTE, liquidity, and spreads instead of delta.
- The default news model is transparent and intentionally simple. You can replace it with a custom NLP model by editing `spy_options_bot/news.py`.
