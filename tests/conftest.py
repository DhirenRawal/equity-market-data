import numpy as np
import pandas as pd
import pytest

from market_data.calendar import sessions_between
from market_data.config import Config


@pytest.fixture
def config():
    return Config(
        start="2020-01-02",
        end="2020-04-01",
        instruments={"AAA": {"sector": "Test"}, "SPY": {"sector": "Benchmark"}},
        max_missing_fraction=0.10,
        max_missing_run=5,
    )


@pytest.fixture
def sessions(config):
    return sessions_between(config.start, config.end, now="2021-01-01T00:00:00Z")


@pytest.fixture
def raw(sessions):
    rng = np.random.default_rng(18)
    frames = []
    for ticker, initial in [("AAA", 100), ("SPY", 300)]:
        close = initial * np.exp(np.cumsum(rng.normal(0, 0.01, len(sessions))))
        frames.append(
            pd.DataFrame(
                {
                    "date": sessions,
                    "ticker": ticker,
                    "open": close * 0.998,
                    "high": close * 1.01,
                    "low": close * 0.99,
                    "provider_close": close,
                    "adjusted_close": close * 0.9,
                    "volume": 1000000.0,
                    "dividends": 0.0,
                    "stock_splits": 0.0,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)
