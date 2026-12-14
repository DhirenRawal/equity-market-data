import logging
import time

import pandas as pd
import yfinance as yf

LOGGER = logging.getLogger(__name__)
PRICE_COLUMNS = ["open", "high", "low", "provider_close", "adjusted_close", "volume"]
ACTION_COLUMNS = ["dividends", "stock_splits"]
RAW_COLUMNS = ["date", "ticker", *PRICE_COLUMNS, *ACTION_COLUMNS]


def normalize_response(frame, ticker):
    """Normalize one symbol without dropping missing rows or silently repairing values."""
    if frame is None or frame.empty:
        raise ValueError(f"no observations returned for {ticker}")
    frame = frame.copy()
    if isinstance(frame.columns, pd.MultiIndex):
        if "Ticker" not in frame.columns.names:
            raise ValueError("unexpected MultiIndex: no named Ticker level")
        frame = frame.xs(ticker, axis=1, level="Ticker")
    frame.columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
    frame = frame.rename(columns={"close": "provider_close", "adj_close": "adjusted_close"})
    missing = set(PRICE_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"{ticker}: missing fields {sorted(missing)}")
    index = pd.DatetimeIndex(frame.index)
    # Daily bars represent local session dates, not instants to shift to another date.
    frame.index = index.tz_localize(None).normalize()
    frame.index.name = "date"
    frame["ticker"] = ticker
    for column in ACTION_COLUMNS:
        if column not in frame:
            raise ValueError(f"{ticker}: missing corporate-action field {column}")
    return frame.reset_index()[RAW_COLUMNS]


def download_one(ticker, start, end, attempts=3, timeout=20):
    last_error = None
    for attempt in range(attempts):
        try:
            response = yf.download(
                ticker,
                start=start,
                end=end,
                interval="1d",
                auto_adjust=False,
                actions=True,
                keepna=True,
                repair=False,
                progress=False,
                threads=False,
                multi_level_index=False,
                ignore_tz=True,
                timeout=timeout,
            )
            return normalize_response(response, ticker)
        except Exception as error:
            last_error = error
            LOGGER.warning("%s download attempt %s/%s: %s", ticker, attempt + 1, attempts, error)
            if attempt + 1 < attempts:
                time.sleep(min(2**attempt, 4))
    raise RuntimeError(f"{ticker}: download failed after {attempts} attempts") from last_error


def download_universe(config, end=None):
    frames, failures = [], {}
    for ticker in config.tickers:
        try:
            LOGGER.info("Downloading %s", ticker)
            frames.append(
                download_one(
                    ticker,
                    config.instrument_start(ticker),
                    end or config.end,
                    config.download_attempts,
                    config.download_timeout,
                )
            )
        except RuntimeError as error:
            failures[ticker] = str(error)
    raw = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=RAW_COLUMNS)
    return raw, failures
