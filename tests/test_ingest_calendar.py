from dataclasses import replace

import pandas as pd
import pytest

from market_data.calendar import sessions_between
from market_data.ingest import download_one, normalize_response


def provider_frame():
    return pd.DataFrame(
        {
            "Open": [100.0, None],
            "High": [102.0, None],
            "Low": [99.0, None],
            "Close": [101.0, None],
            "Adj Close": [95.0, None],
            "Volume": [1000.0, None],
            "Dividends": [0.0, 0.0],
            "Stock Splits": [0.0, 0.0],
        },
        index=pd.date_range("2020-01-02", periods=2, tz="America/New_York"),
    )


def test_single_ticker_preserves_missing_rows():
    result = normalize_response(provider_frame(), "AAA")
    assert len(result) == 2
    assert pd.isna(result.adjusted_close.iloc[1])
    assert result.date.dt.tz is None
    assert result.date.iloc[0] == pd.Timestamp("2020-01-02")


def test_named_multiindex_normalization():
    frame = provider_frame()
    frame.columns = pd.MultiIndex.from_product([frame.columns, ["AAA"]], names=["Price", "Ticker"])
    result = normalize_response(frame, "AAA")
    assert result.provider_close.iloc[0] == 101


def test_schema_drift_is_error():
    with pytest.raises(ValueError, match="missing fields"):
        normalize_response(provider_frame().drop(columns="Adj Close"), "AAA")


def test_empty_response_is_error():
    with pytest.raises(ValueError, match="no observations"):
        normalize_response(pd.DataFrame(), "AAA")


def test_download_retries_empty_response(monkeypatch):
    import market_data.ingest as ingest

    responses = iter([pd.DataFrame(), provider_frame()])
    monkeypatch.setattr(ingest.yf, "download", lambda *a, **k: next(responses))
    monkeypatch.setattr(ingest.time, "sleep", lambda value: None)
    result = download_one("AAA", "2020-01-01", "2020-01-04", attempts=2)
    assert len(result) == 2


def test_holidays_and_weekends_excluded():
    sessions = sessions_between("2020-07-01", "2020-07-07", now="2021-01-01")
    assert list(sessions.strftime("%Y-%m-%d")) == ["2020-07-01", "2020-07-02", "2020-07-06"]


def test_incomplete_and_unsettled_sessions_excluded():
    before_close = sessions_between("2020-07-01", "2020-07-03", now="2020-07-02T19:00:00Z")
    after_buffer = sessions_between("2020-07-01", "2020-07-03", now="2020-07-02T20:31:00Z")
    assert len(before_close) == 1
    assert len(after_buffer) == 2


def test_invalid_config_rejected(config):
    with pytest.raises(ValueError):
        replace(config, benchmark="UNKNOWN")
    with pytest.raises(ValueError):
        replace(config, start="2021-01-01")


def test_holiday_at_requested_start_and_exclusive_end():
    sessions = sessions_between("2010-01-01", "2010-01-06", now="2011-01-01")
    assert list(sessions.strftime("%Y-%m-%d")) == ["2010-01-04", "2010-01-05"]


def test_session_window_before_any_completed_session():
    sessions = sessions_between("2020-01-02", "2020-01-04", now="2020-01-01T00:00:00Z")
    assert len(sessions) == 0
