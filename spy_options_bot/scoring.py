from __future__ import annotations

from dataclasses import dataclass
from typing import List, Literal

from .config import BotConfig
from .indicators import TechnicalSnapshot
from .news import NewsSnapshot
from .options import OptionCandidate

SignalSide = Literal["CALL", "PUT", "NEUTRAL"]


@dataclass(frozen=True)
class Signal:
    symbol: str
    side: SignalSide
    blended_score: float
    technical_score: float
    news_score: float
    confidence: str
    should_alert: bool
    summary: str
    reasons: List[str]
    risks: List[str]
    option_candidates: List[OptionCandidate]


def build_signal(
    symbol: str,
    technical: TechnicalSnapshot,
    news: NewsSnapshot,
    call_candidates: List[OptionCandidate],
    put_candidates: List[OptionCandidate],
    config: BotConfig,
    force: bool = False,
) -> Signal:
    blended = (
        technical.score * config.technical_weight
        + news.score * config.news_weight
    )

    if blended >= config.call_threshold:
        side: SignalSide = "CALL"
        candidates = call_candidates
        summary = "Bullish call setup"
    elif blended <= config.put_threshold:
        side = "PUT"
        candidates = put_candidates
        summary = "Bearish put / short-bias setup"
    else:
        side = "NEUTRAL"
        candidates = []
        summary = "No high-conviction options setup"

    should_alert = force or (
        side != "NEUTRAL" and abs(blended) >= config.min_abs_score_to_alert
    )

    confidence = _confidence(blended, technical.score, news.score)
    reasons = _merge_reasons(technical.reasons, news.reasons)
    risks = _merge_reasons(technical.risks, news.risks)

    if side == "CALL" and not call_candidates:
        risks.append("no call contracts passed the liquidity/spread filters")
    elif side == "PUT" and not put_candidates:
        risks.append("no put contracts passed the liquidity/spread filters")

    return Signal(
        symbol=symbol,
        side=side,
        blended_score=blended,
        technical_score=technical.score,
        news_score=news.score,
        confidence=confidence,
        should_alert=should_alert,
        summary=summary,
        reasons=reasons[:8],
        risks=risks[:8],
        option_candidates=candidates,
    )


def _confidence(blended: float, technical_score: float, news_score: float) -> str:
    absolute = abs(blended)
    agreement_bonus = 0
    if technical_score == 0 or news_score == 0:
        agreement_bonus = 0
    elif (technical_score > 0 and news_score > 0) or (technical_score < 0 and news_score < 0):
        agreement_bonus = 10
    else:
        agreement_bonus = -12

    adjusted = absolute + agreement_bonus
    if adjusted >= 60:
        return "high"
    if adjusted >= 38:
        return "medium"
    return "low"


def _merge_reasons(*groups: List[str]) -> List[str]:
    result: List[str] = []
    seen = set()
    for group in groups:
        for reason in group:
            if reason not in seen:
                seen.add(reason)
                result.append(reason)
    return result
