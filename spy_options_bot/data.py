from __future__ import annotations

import logging
from typing import Dict, List, Tuple

import pandas as pd
import yfinance as yf

LOGGER = logging.getLogger(__name__)


class MarketDataError(RuntimeError):
    """Raised when market data cannot be fetched or normalized."""


class MarketDataClient:
    def fetch_history(self, symbol: str, period: str, interval: str) -> pd.DataFrame:
        LOGGER.info("Fetching %s history period=%s interval=%s", symbol, period, interval)
        frame = yf.download(
            tickers=symbol,
            period=period,
            interval=interval,
            auto_adjust=False,
            progress=False,
            threads=False,
        )
        frame = self._normalize_history(frame)
        if frame.empty:
            raise MarketDataError(f"No historical price data returned for {symbol}")
        return frame

    def fetch_options(
        self,
        symbol: str,
    ) -> Tuple[float, List[str], Dict[str, Tuple[pd.DataFrame, pd.DataFrame]]]:
        ticker = yf.Ticker(symbol)
        spot = self._fetch_spot(ticker, symbol)
        expirations = list(ticker.options or [])
        chains: Dict[str, Tuple[pd.DataFrame, pd.DataFrame]] = {}
        for expiration in expirations:
            try:
                chain = ticker.option_chain(expiration)
                chains[expiration] = (chain.calls.copy(), chain.puts.copy())
            except Exception as exc:  # pragma: no cover - provider/network behavior
                LOGGER.warning("Could not fetch option chain %s %s: %s", symbol, expiration, exc)
        return spot, expirations, chains

    @staticmethod
    def _fetch_spot(ticker: yf.Ticker, symbol: str) -> float:
        try:
            fast_info = getattr(ticker, "fast_info", None)
            last_price = fast_info.get("lastPrice") if fast_info else None
            if last_price:
                return float(last_price)
        except Exception:
            pass

        history = ticker.history(period="5d", interval="1d", auto_adjust=False)
        history = MarketDataClient._normalize_history(history)
        if history.empty:
            raise MarketDataError(f"Could not determine current spot price for {symbol}")
        return float(history["Close"].dropna().iloc[-1])

    @staticmethod
    def _normalize_history(frame: pd.DataFrame) -> pd.DataFrame:
        if frame is None or frame.empty:
            return pd.DataFrame()

        normalized = frame.copy()
        if isinstance(normalized.columns, pd.MultiIndex):
            normalized.columns = [
                col[0] if isinstance(col, tuple) and len(col) > 0 else col
                for col in normalized.columns
            ]

        rename_map = {column: str(column).title() for column in normalized.columns}
        normalized = normalized.rename(columns=rename_map)

        required = {"Open", "High", "Low", "Close", "Volume"}
        missing = sorted(required - set(normalized.columns))
        if missing:
            raise MarketDataError(f"Historical data missing columns: {', '.join(missing)}")

        normalized = normalized.sort_index()
        numeric_columns = ["Open", "High", "Low", "Close", "Volume"]
        for column in numeric_columns:
            normalized[column] = pd.to_numeric(normalized[column], errors="coerce")
        return normalized.dropna(subset=["Open", "High", "Low", "Close"])
