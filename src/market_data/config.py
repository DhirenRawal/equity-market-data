from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd
import yaml


@dataclass(frozen=True)
class Config:
    start: str
    end: str
    instruments: dict
    benchmark: str = "SPY"
    calendar: str = "XNYS"
    data_dir: str = "data"
    annualization: int = 252
    risk_free_annual: float = 0.0
    volatility_window: int = 21
    extreme_return: float = 0.40
    stale_sessions: int = 5
    max_missing_fraction: float = 0.01
    max_missing_run: int = 5
    download_attempts: int = 3
    download_timeout: int = 20

    def __post_init__(self):
        if pd.Timestamp(self.start) >= pd.Timestamp(self.end):
            raise ValueError("start must precede the exclusive end date")
        if self.benchmark not in self.instruments:
            raise ValueError("benchmark must be included in instruments")
        if not self.instruments:
            raise ValueError("instruments cannot be empty")
        if not 0 <= self.max_missing_fraction < 1:
            raise ValueError("max_missing_fraction must be in [0, 1)")
        if (
            min(
                self.annualization,
                self.max_missing_run,
                self.stale_sessions,
                self.download_attempts,
                self.download_timeout,
            )
            < 1
        ):
            raise ValueError("counts and timeouts must be positive")
        if self.volatility_window < 2 or self.risk_free_annual <= -1:
            raise ValueError("invalid volatility window or risk-free rate")
        for ticker, meta in self.instruments.items():
            if not ticker or not isinstance(meta, dict) or "sector" not in meta:
                raise ValueError(f"invalid instrument specification: {ticker}")
            if pd.Timestamp(self.instrument_start(ticker)) >= pd.Timestamp(self.end):
                raise ValueError(f"no requested coverage for {ticker}")

    @property
    def tickers(self):
        return list(self.instruments)

    def instrument_start(self, ticker):
        return max(self.start, str(self.instruments[ticker].get("start", self.start)))

    def to_dict(self):
        return asdict(self)


def load_config(path):
    path = Path(path).resolve()
    with path.open() as stream:
        values = yaml.safe_load(stream)
    return Config(**values), path.parent
