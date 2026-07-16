from __future__ import annotations

import html
from datetime import datetime
from typing import Iterable, List

from .indicators import TechnicalSnapshot
from .news import NewsSnapshot
from .options import OptionCandidate
from .scoring import Signal


def format_telegram_message(
    signal: Signal,
    technical: TechnicalSnapshot,
    news: NewsSnapshot,
) -> str:
    direction_label = {"CALL": "[CALL]", "PUT": "[PUT]", "NEUTRAL": "[NEUTRAL]"}[signal.side]
    lines: List[str] = [
        f"{direction_label} <b>{html.escape(signal.symbol)} Options Alert</b>",
        f"<b>{html.escape(signal.summary)}</b>",
        "",
        (
            f"Score: <b>{signal.blended_score:.1f}</b> "
            f"(technical {signal.technical_score:.1f}, news {signal.news_score:.1f})"
        ),
        f"Confidence: <b>{html.escape(signal.confidence.upper())}</b>",
        (
            f"Spot: <b>${technical.close:.2f}</b> "
            f"({technical.change_pct:+.2f}% last bar)"
        ),
        (
            f"RSI {technical.rsi14:.1f} | MACD hist {technical.macd_hist:+.2f} | "
            f"Vol {technical.volume_ratio:.2f}x"
        ),
        (
            f"Support ${technical.support:.2f} | Resistance ${technical.resistance:.2f} | "
            f"ATR ${technical.atr14:.2f}"
        ),
        "",
    ]

    if signal.reasons:
        lines.extend(["<b>Why</b>", *_bullet_lines(signal.reasons), ""])
    if signal.risks:
        lines.extend(["<b>Risks</b>", *_bullet_lines(signal.risks), ""])

    if signal.option_candidates:
        lines.append("<b>Option Candidates</b>")
        for candidate in signal.option_candidates:
            lines.append(_format_candidate(candidate))
        lines.append("")
    elif signal.side != "NEUTRAL":
        lines.extend(
            [
                "<b>Option Candidates</b>",
                "No contracts passed the configured liquidity/spread filters.",
                "",
            ]
        )

    if news.top_items:
        lines.append("<b>News Tape</b>")
        for item in news.top_items[:3]:
            sign = "+" if item.sentiment > 0 else ""
            title = html.escape(item.title[:180])
            source = html.escape(item.source)
            lines.append(f"- {title} ({source}, {sign}{item.sentiment:.0f})")
        lines.append("")

    lines.extend(
        [
            f"News items: {news.item_count} "
            f"(+{news.positive_count} / -{news.negative_count} / neutral {news.neutral_count})",
            f"As of: {html.escape(_short_as_of(technical.as_of))}",
            "",
            (
                "<i>Research alert only. Not financial advice. "
                "Confirm live quotes and risk before trading.</i>"
            ),
        ]
    )
    return "\n".join(lines).strip()


def _format_candidate(candidate: OptionCandidate) -> str:
    side_label = "Call" if candidate.side == "call" else "Put"
    return (
        f"- {html.escape(candidate.contract_symbol)} | {side_label} "
        f"${candidate.strike:.0f} {candidate.expiration} ({candidate.dte} DTE) | "
        f"bid/ask ${candidate.bid:.2f}/${candidate.ask:.2f} | "
        f"OI {candidate.open_interest:,}, vol {candidate.volume:,}, "
        f"spread {candidate.spread_pct:.0%}, IV {candidate.implied_volatility:.0%}"
    )


def _bullet_lines(items: Iterable[str]) -> List[str]:
    return [f"- {html.escape(item)}" for item in items]


def _short_as_of(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace(" 00:00:00", ""))
        return parsed.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return value
