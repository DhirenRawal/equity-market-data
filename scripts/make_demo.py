"""Create explicitly synthetic offline inputs. Never use these as market evidence."""

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from market_data.calendar import sessions_between

ROOT = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(71)
sessions = sessions_between("2017-01-01", "2023-01-01", now="2024-01-01")
market = rng.standard_t(6, len(sessions)) * 0.007
market[(sessions >= "2020-02-19") & (sessions < "2020-03-24")] *= 3
frames = []
for ticker, beta in [("AAA", 0.8), ("BBB", 1.2), ("SPY", 1.0)]:
    noise = rng.normal(0, 0.004, len(sessions)) if ticker != "SPY" else 0
    close = 100 * np.exp(np.cumsum(beta * market + noise + 0.0002))
    frames.append(
        pd.DataFrame(
            {
                "date": sessions,
                "ticker": ticker,
                "open": close * 0.999,
                "high": close * 1.01,
                "low": close * 0.99,
                "provider_close": close,
                "adjusted_close": close,
                "volume": rng.integers(100000, 2000000, len(sessions)),
                "dividends": 0.0,
                "stock_splits": 0.0,
            }
        )
    )
path = ROOT / "examples/synthetic_prices.parquet"
pd.concat(frames, ignore_index=True).to_parquet(path, index=False)
config = {
    "start": "2017-01-01",
    "end": "2023-01-01",
    "data_dir": "../data_demo",
    "benchmark": "SPY",
    "instruments": {
        "AAA": {"sector": "Synthetic"},
        "BBB": {"sector": "Synthetic"},
        "SPY": {"sector": "Synthetic benchmark"},
    },
}
(ROOT / "examples/config_demo.yaml").write_text(yaml.safe_dump(config, sort_keys=False))
print("Created synthetic demo input; source label must remain synthetic_demo.")
