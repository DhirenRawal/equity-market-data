from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from market_data.validate import validate


def test_valid_input_passes(raw, config, sessions):
    result = validate(raw, config, sessions)
    assert result.passed
    assert result.issues.empty


@pytest.mark.parametrize(
    "column,value,check",
    [
        ("open", 1e6, "invalid_ohlc"),
        ("low", -1, "nonpositive_price"),
        ("adjusted_close", np.inf, "nonfinite_price"),
        ("volume", -1, "invalid_volume"),
        ("open", "broken", "nonnumeric"),
        ("stock_splits", -2, "invalid_action"),
    ],
)
def test_invalid_values_block_publication(raw, config, sessions, column, value, check):
    raw[column] = raw[column].astype(object)
    raw.loc[0, column] = value
    result = validate(raw, config, sessions)
    assert not result.passed
    assert check in set(result.issues.check)


def test_duplicate_reports_both_occurrences(raw, config, sessions):
    raw = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    result = validate(raw, config, sessions)
    assert not result.passed
    assert result.issues.check.eq("duplicate_key").sum() == 2


def test_missing_session_is_restored_without_filling(raw, config, sessions):
    missing_date = raw.loc[7, "date"]
    result = validate(raw.drop(index=7), config, sessions)
    row = result.clean.loc[result.clean.ticker.eq("AAA") & result.clean.date.eq(missing_date)].iloc[
        0
    ]
    assert result.passed
    assert pd.isna(row.adjusted_close)
    assert not row.source_row_present


def test_missing_ticker_is_error(raw, config, sessions):
    result = validate(raw.loc[raw.ticker.eq("SPY")], config, sessions)
    assert not result.passed
    assert "unusable_ticker" in set(result.issues.check)


def test_large_move_is_warning_not_deleted(raw, config, sessions):
    raw.loc[7, ["open", "high", "low", "provider_close", "adjusted_close"]] *= 2
    result = validate(raw, config, sessions)
    assert result.passed
    assert "extreme_return" in set(result.issues.check)
    assert len(result.clean) == len(raw)


def test_repeated_prices_flagged_not_removed(raw, config, sessions):
    values = raw.loc[0, ["open", "high", "low", "provider_close", "adjusted_close"]].to_numpy()
    raw.loc[0:6, ["open", "high", "low", "provider_close", "adjusted_close"]] = values
    result = validate(raw, config, sessions)
    assert result.passed
    assert "repeated_close" in set(result.issues.check)


def test_coverage_limits_block_long_gap(raw, config, sessions):
    result = validate(raw.drop(index=range(2, 10)), config, sessions)
    assert not result.passed
    assert "coverage_limit" in set(result.issues.check)


def test_instrument_start_excludes_prelisting_sessions(raw, config, sessions):
    start = sessions[10]
    config = replace(
        config,
        instruments={
            "AAA": {"sector": "Test", "start": str(start.date())},
            "SPY": {"sector": "Benchmark"},
        },
    )
    raw = raw.loc[~(raw.ticker.eq("AAA") & raw.date.lt(start))]
    result = validate(raw, config, sessions)
    assert result.passed
    assert result.clean.loc[result.clean.ticker.eq("AAA"), "date"].min() == start


def test_weekend_observation_is_error(raw, config, sessions):
    extra = raw.iloc[[0]].copy()
    extra["date"] = pd.Timestamp("2020-01-04")
    result = validate(pd.concat([raw, extra], ignore_index=True), config, sessions)
    assert not result.passed
    assert "outside_expected_sessions" in set(result.issues.check)


def test_missing_schema_is_reported(raw, config, sessions):
    result = validate(raw.drop(columns="adjusted_close"), config, sessions)
    assert not result.passed
    assert result.issues.check.iloc[0] == "schema"


def test_input_not_mutated(raw, config, sessions):
    before = raw.copy(deep=True)
    validate(raw, config, sessions)
    pd.testing.assert_frame_equal(before, raw)
