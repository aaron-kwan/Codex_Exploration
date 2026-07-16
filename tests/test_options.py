from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from spy_options_bot.config import BotConfig
from spy_options_bot.options import select_option_candidates


def test_select_option_candidates_filters_liquid_calls() -> None:
    expiration = (date.today() + timedelta(days=21)).strftime("%Y-%m-%d")
    calls = pd.DataFrame(
        [
            {
                "contractSymbol": "SPYTESTC001",
                "strike": 505,
                "bid": 4.9,
                "ask": 5.1,
                "lastPrice": 5.0,
                "volume": 500,
                "openInterest": 2000,
                "impliedVolatility": 0.22,
                "inTheMoney": False,
            },
            {
                "contractSymbol": "SPYTESTC002",
                "strike": 550,
                "bid": 0.1,
                "ask": 1.0,
                "lastPrice": 0.5,
                "volume": 1,
                "openInterest": 1,
                "impliedVolatility": 0.9,
                "inTheMoney": False,
            },
        ]
    )
    puts = pd.DataFrame()
    candidates = select_option_candidates(500, {expiration: (calls, puts)}, "call", BotConfig())

    assert len(candidates) == 1
    assert candidates[0].contract_symbol == "SPYTESTC001"
