from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import feedparser
import requests

LOGGER = logging.getLogger(__name__)


POSITIVE_TERMS: Dict[str, float] = {
    "beat expectations": 2.0,
    "soft landing": 2.0,
    "rate cut": 1.8,
    "cuts rates": 1.8,
    "dovish": 1.6,
    "cooling inflation": 1.5,
    "inflation cools": 1.5,
    "jobs growth": 1.1,
    "stimulus": 1.2,
    "easing": 1.1,
    "rally": 1.0,
    "risk-on": 1.3,
    "record high": 1.0,
    "ceasefire": 1.2,
    "trade deal": 1.2,
    "strong earnings": 1.2,
    "growth optimism": 1.2,
    "treasury yields fall": 1.4,
    "oil prices fall": 0.8,
}

NEGATIVE_TERMS: Dict[str, float] = {
    "miss expectations": 2.0,
    "recession": 2.0,
    "hard landing": 2.0,
    "hawkish": 1.7,
    "rate hike": 1.7,
    "raises rates": 1.7,
    "hot inflation": 1.8,
    "inflation accelerates": 1.8,
    "treasury yields rise": 1.4,
    "yields spike": 1.5,
    "selloff": 1.4,
    "risk-off": 1.5,
    "war": 1.5,
    "missile": 1.3,
    "sanctions": 1.2,
    "tariff": 1.4,
    "bank crisis": 1.7,
    "default": 1.8,
    "shutdown": 1.1,
    "layoffs": 1.0,
    "weak guidance": 1.4,
    "oil prices surge": 0.9,
}

GLOBAL_CONTEXT_TERMS = {
    "china",
    "europe",
    "eurozone",
    "japan",
    "boj",
    "ecb",
    "fed",
    "federal reserve",
    "cpi",
    "pce",
    "jobs",
    "payrolls",
    "treasury",
    "yield",
    "dollar",
    "oil",
    "geopolitical",
    "war",
    "election",
    "tariff",
    "earnings",
    "ai",
    "chips",
    "semiconductor",
}


@dataclass(frozen=True)
class NewsItem:
    title: str
    source: str
    published_at: Optional[datetime]
    url: Optional[str] = None
    summary: str = ""
    sentiment: float = 0.0
    matched_terms: Tuple[str, ...] = ()


@dataclass(frozen=True)
class NewsSnapshot:
    score: float
    item_count: int
    positive_count: int
    negative_count: int
    neutral_count: int
    top_items: List[NewsItem]
    reasons: List[str]
    risks: List[str]
    source_errors: List[str]


class NewsClient:
    def __init__(
        self,
        rss_feeds: Sequence[str],
        newsapi_key: Optional[str],
        max_items: int,
        lookback_hours: int,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.rss_feeds = list(rss_feeds)
        self.newsapi_key = newsapi_key
        self.max_items = max_items
        self.lookback_hours = lookback_hours
        self.session = session or requests.Session()

    def fetch(self, symbol: str) -> NewsSnapshot:
        items: List[NewsItem] = []
        source_errors: List[str] = []

        for feed_url in self.rss_feeds:
            try:
                items.extend(self._fetch_rss(feed_url))
            except Exception as exc:  # pragma: no cover - provider/network behavior
                LOGGER.warning("RSS fetch failed for %s: %s", feed_url, exc)
                source_errors.append(f"RSS failed: {feed_url}")

        if self.newsapi_key:
            try:
                items.extend(self._fetch_newsapi(symbol))
            except Exception as exc:  # pragma: no cover - provider/network behavior
                LOGGER.warning("NewsAPI fetch failed: %s", exc)
                source_errors.append("NewsAPI failed")

        items = self._dedupe(items)
        items = self._filter_recent(items)
        scored = [score_news_item(item) for item in items]
        scored = sorted(scored, key=_news_sort_key, reverse=True)[: self.max_items]
        return summarize_news(scored, source_errors)

    def _fetch_rss(self, feed_url: str) -> List[NewsItem]:
        parsed = feedparser.parse(feed_url)
        source = getattr(parsed.feed, "title", None) or feed_url
        items: List[NewsItem] = []
        for entry in parsed.entries:
            published = _parse_date(
                getattr(entry, "published", None) or getattr(entry, "updated", None)
            )
            items.append(
                NewsItem(
                    title=_clean_text(getattr(entry, "title", "")),
                    source=_clean_text(source),
                    published_at=published,
                    url=getattr(entry, "link", None),
                    summary=_clean_text(getattr(entry, "summary", "")),
                )
            )
        return items

    def _fetch_newsapi(self, symbol: str) -> List[NewsItem]:
        query = (
            f'({symbol} OR "S&P 500" OR "Federal Reserve" OR inflation OR "Treasury yields" '
            'OR "global markets" OR China OR Europe)'
        )
        params = {
            "q": query,
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": min(self.max_items, 100),
            "apiKey": self.newsapi_key,
        }
        response = self.session.get(
            "https://newsapi.org/v2/everything",
            params=params,
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        items: List[NewsItem] = []
        for article in payload.get("articles", []):
            source = article.get("source") or {}
            published = _parse_date(article.get("publishedAt"))
            items.append(
                NewsItem(
                    title=_clean_text(article.get("title", "")),
                    source=_clean_text(source.get("name") or "NewsAPI"),
                    published_at=published,
                    url=article.get("url"),
                    summary=_clean_text(article.get("description", "")),
                )
            )
        return items

    def _filter_recent(self, items: Iterable[NewsItem]) -> List[NewsItem]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.lookback_hours)
        result = []
        for item in items:
            if item.published_at is None or item.published_at >= cutoff:
                result.append(item)
        return result

    @staticmethod
    def _dedupe(items: Iterable[NewsItem]) -> List[NewsItem]:
        seen = set()
        unique: List[NewsItem] = []
        for item in items:
            key = (item.title.lower().strip(), item.url or "")
            if not item.title or key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique


def score_news_item(item: NewsItem) -> NewsItem:
    text = f"{item.title} {item.summary}".lower()
    raw = 0.0
    matched: List[str] = []

    for term, weight in POSITIVE_TERMS.items():
        if term in text:
            raw += weight
            matched.append(term)
    for term, weight in NEGATIVE_TERMS.items():
        if term in text:
            raw -= weight
            matched.append(term)

    context_hits = sum(1 for term in GLOBAL_CONTEXT_TERMS if term in text)
    if context_hits >= 2:
        raw *= 1.15

    raw = max(-5.0, min(5.0, raw))
    sentiment = (raw / 5.0) * 100
    return NewsItem(
        title=item.title,
        source=item.source,
        published_at=item.published_at,
        url=item.url,
        summary=item.summary,
        sentiment=sentiment,
        matched_terms=tuple(matched[:6]),
    )


def summarize_news(items: Sequence[NewsItem], source_errors: Sequence[str]) -> NewsSnapshot:
    if not items:
        return NewsSnapshot(
            score=0.0,
            item_count=0,
            positive_count=0,
            negative_count=0,
            neutral_count=0,
            top_items=[],
            reasons=["no recent news items were available"],
            risks=["news input is unavailable or stale"],
            source_errors=list(source_errors),
        )

    positive = [item for item in items if item.sentiment > 12]
    negative = [item for item in items if item.sentiment < -12]
    neutral = [item for item in items if -12 <= item.sentiment <= 12]

    weighted_scores = []
    for item in items:
        recency_weight = _recency_weight(item.published_at)
        weighted_scores.append(item.sentiment * recency_weight)
    total_weight = sum(_recency_weight(item.published_at) for item in items)
    score = sum(weighted_scores) / max(1.0, total_weight)
    score = max(-100.0, min(100.0, score))

    top_items = sorted(items, key=lambda item: abs(item.sentiment), reverse=True)[:5]
    reasons: List[str] = []
    risks: List[str] = []
    if score > 15:
        reasons.append("recent headlines skew supportive")
    elif score < -15:
        reasons.append("recent headlines skew defensive")
    else:
        reasons.append("recent headlines are mixed or neutral")

    if negative and positive:
        risks.append("news tape is mixed")
    if source_errors:
        risks.append("one or more news sources failed")

    return NewsSnapshot(
        score=score,
        item_count=len(items),
        positive_count=len(positive),
        negative_count=len(negative),
        neutral_count=len(neutral),
        top_items=list(top_items),
        reasons=reasons,
        risks=risks,
        source_errors=list(source_errors),
    )


def _recency_weight(published_at: Optional[datetime]) -> float:
    if published_at is None:
        return 0.6
    age_hours = max(0.0, (datetime.now(timezone.utc) - published_at).total_seconds() / 3600)
    if age_hours <= 6:
        return 1.5
    if age_hours <= 18:
        return 1.0
    return 0.7


def _parse_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        if value.endswith("Z"):
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except Exception:
            return None


def _clean_text(value: object) -> str:
    return " ".join(str(value or "").replace("\n", " ").split())


def _news_sort_key(item: NewsItem) -> Tuple[float, datetime]:
    return (
        abs(item.sentiment),
        item.published_at or datetime.fromtimestamp(0, timezone.utc),
    )
