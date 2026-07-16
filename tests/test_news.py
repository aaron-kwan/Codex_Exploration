from __future__ import annotations

from datetime import datetime, timezone

from spy_options_bot.news import NewsItem, score_news_item, summarize_news


def test_news_sentiment_scores_market_terms() -> None:
    positive = score_news_item(
        NewsItem(
            title="Stocks rally as inflation cools and Treasury yields fall",
            source="Unit Test",
            published_at=datetime.now(timezone.utc),
        )
    )
    negative = score_news_item(
        NewsItem(
            title="Markets selloff as hot inflation raises recession fears",
            source="Unit Test",
            published_at=datetime.now(timezone.utc),
        )
    )

    assert positive.sentiment > 0
    assert negative.sentiment < 0


def test_news_summary_tracks_counts() -> None:
    items = [
        score_news_item(
            NewsItem(
                title="Stocks rally as rate cut hopes rise",
                source="Unit Test",
                published_at=datetime.now(timezone.utc),
            )
        ),
        score_news_item(
            NewsItem(
                title="Treasury yields spike as inflation accelerates",
                source="Unit Test",
                published_at=datetime.now(timezone.utc),
            )
        ),
    ]
    snapshot = summarize_news(items, [])

    assert snapshot.item_count == 2
    assert snapshot.positive_count == 1
    assert snapshot.negative_count == 1
