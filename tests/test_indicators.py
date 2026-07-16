from __future__ import annotations

import numpy as np
import pandas as pd

from spy_options_bot.indicators import build_technical_snapshot, compute_indicators


def test_compute_indicators_and_snapshot_for_uptrend() -> None:
    periods = 240
    index = pd.date_range("2025-01-01", periods=periods, freq="D")
    close = pd.Series(np.linspace(400, 500, periods), index=index)
    frame = pd.DataFrame(
        {
            "Open": close - 0.5,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": np.full(periods, 1_000_000),
        },
        index=index,
    )

    indicators = compute_indicators(frame)
    snapshot = build_technical_snapshot(indicators)

    assert snapshot.close == 500
    assert snapshot.sma20 > snapshot.sma50
    assert snapshot.score > 0
    assert snapshot.resistance >= snapshot.close
