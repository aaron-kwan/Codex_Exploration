from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, List, Tuple

import pandas as pd

from .config import BotConfig


@dataclass(frozen=True)
class OptionCandidate:
    contract_symbol: str
    side: str
    expiration: str
    dte: int
    strike: float
    bid: float
    ask: float
    mid: float
    spread_pct: float
    last_price: float
    volume: int
    open_interest: int
    implied_volatility: float
    in_the_money: bool
    moneyness: float
    score: float


def select_option_candidates(
    spot: float,
    chains: Dict[str, Tuple[pd.DataFrame, pd.DataFrame]],
    side: str,
    config: BotConfig,
) -> List[OptionCandidate]:
    side = side.lower()
    if side not in {"call", "put"}:
        raise ValueError("side must be 'call' or 'put'")

    today = date.today()
    candidates: List[OptionCandidate] = []

    for expiration, (calls, puts) in chains.items():
        try:
            expiry_date = datetime.strptime(expiration, "%Y-%m-%d").date()
        except ValueError:
            continue
        dte = (expiry_date - today).days
        if dte < config.min_dte or dte > config.max_dte:
            continue

        chain = calls if side == "call" else puts
        if chain is None or chain.empty:
            continue

        for _, row in chain.iterrows():
            candidate = _row_to_candidate(row, side, expiration, dte, spot)
            if candidate is None:
                continue
            if not _passes_filters(candidate, config):
                continue
            candidates.append(
                OptionCandidate(
                    **{
                        **candidate.__dict__,
                        "score": _score_candidate(candidate, spot, config),
                    }
                )
            )

    candidates = sorted(candidates, key=lambda item: item.score, reverse=True)
    return candidates[: config.max_option_candidates]


def _row_to_candidate(
    row: pd.Series,
    side: str,
    expiration: str,
    dte: int,
    spot: float,
) -> OptionCandidate:
    strike = _num(row.get("strike"))
    bid = _num(row.get("bid"))
    ask = _num(row.get("ask"))
    last_price = _num(row.get("lastPrice"))
    volume = int(_num(row.get("volume"), 0))
    open_interest = int(_num(row.get("openInterest"), 0))
    implied_volatility = _num(row.get("impliedVolatility"), 0)
    contract_symbol = str(row.get("contractSymbol") or "")

    if not contract_symbol or strike <= 0 or ask <= 0:
        return None

    mid = (bid + ask) / 2 if bid > 0 else ask
    spread_pct = (ask - bid) / mid if mid > 0 and bid > 0 else 1.0
    moneyness = (strike - spot) / spot

    return OptionCandidate(
        contract_symbol=contract_symbol,
        side=side,
        expiration=expiration,
        dte=dte,
        strike=strike,
        bid=bid,
        ask=ask,
        mid=mid,
        spread_pct=spread_pct,
        last_price=last_price,
        volume=volume,
        open_interest=open_interest,
        implied_volatility=implied_volatility,
        in_the_money=bool(row.get("inTheMoney", False)),
        moneyness=moneyness,
        score=0.0,
    )


def _passes_filters(candidate: OptionCandidate, config: BotConfig) -> bool:
    if candidate.open_interest < config.min_open_interest:
        return False
    if candidate.volume < config.min_volume:
        return False
    if candidate.spread_pct > config.max_spread_pct:
        return False
    if candidate.ask > config.max_ask:
        return False

    if candidate.side == "call":
        return config.call_min_moneyness <= candidate.moneyness <= config.call_max_moneyness
    return config.put_min_moneyness <= candidate.moneyness <= config.put_max_moneyness


def _score_candidate(candidate: OptionCandidate, spot: float, config: BotConfig) -> float:
    target_dte = (config.min_dte + config.max_dte) / 2
    dte_score = 100 - min(100, abs(candidate.dte - target_dte) * 4)
    spread_score = max(0.0, 100 - (candidate.spread_pct / max(config.max_spread_pct, 0.01)) * 100)
    oi_score = min(100.0, candidate.open_interest / max(config.min_open_interest, 1) * 25)
    volume_score = min(100.0, candidate.volume / max(config.min_volume, 1) * 25)

    if candidate.side == "call":
        ideal_moneyness = 0.015
    else:
        ideal_moneyness = -0.015
    moneyness_score = 100 - min(100, abs(candidate.moneyness - ideal_moneyness) * 1800)

    iv_penalty = 0.0
    if candidate.implied_volatility > 0.45:
        iv_penalty = min(20.0, (candidate.implied_volatility - 0.45) * 60)

    return (
        dte_score * 0.20
        + spread_score * 0.25
        + oi_score * 0.20
        + volume_score * 0.15
        + moneyness_score * 0.20
        - iv_penalty
    )


def _num(value: object, fallback: float = 0.0) -> float:
    try:
        result = float(value)
        if pd.isna(result):
            return fallback
        return result
    except Exception:
        return fallback
