import numpy as np
import pandas as pd
import pytest

from market_data.features import add_features
from market_data.validate import validate


def test_unsorted_input_same_features(raw, config, sessions):
    clean = validate(raw, config, sessions).clean
    expected = add_features(clean)
    actual = add_features(clean.sample(frac=1, random_state=7))
    pd.testing.assert_frame_equal(actual, expected)


def test_return_does_not_cross_tickers(raw, config, sessions):
    features = add_features(validate(raw, config, sessions).clean)
    assert features.groupby("ticker").head(1)["return"].isna().all()


def test_known_return_and_drawdown():
    frame = pd.DataFrame(
        {
            "date": pd.date_range("2020-01-01", periods=4),
            "ticker": "AAA",
            "adjusted_close": [100.0, 110.0, 99.0, 120.0],
        }
    )
    out = add_features(frame, window=2)
    np.testing.assert_allclose(out["return"].iloc[1:3], [0.1, -0.1])
    assert out.drawdown.iloc[2] == pytest.approx(-0.1)
    assert out.drawdown.iloc[3] == 0
    assert out.volatility_annualized.iloc[:2].isna().all()


def test_gap_invalidates_both_adjacent_returns_and_rolling_window(raw, config, sessions):
    raw = raw.drop(index=30)
    features = add_features(validate(raw, config, sessions).clean)
    aaa = features.loc[features.ticker.eq("AAA")].reset_index(drop=True)
    assert aaa["return"].iloc[30:32].isna().all()
    assert aaa.volatility_annualized.iloc[30:52].isna().all()
    assert pd.notna(aaa.volatility_annualized.iloc[52])


def test_adjusted_series_used_instead_of_split_jump():
    frame = pd.DataFrame(
        {
            "date": pd.date_range("2020-01-01", periods=3),
            "ticker": "AAA",
            "provider_close": [100.0, 25.0, 26.0],
            "adjusted_close": [25.0, 25.0, 26.0],
        }
    )
    out = add_features(frame)
    assert out["return"].iloc[1] == 0
    assert out["return"].iloc[2] == pytest.approx(0.04)


def test_duplicate_features_rejected(raw):
    with pytest.raises(ValueError, match="duplicate"):
        add_features(pd.concat([raw, raw.iloc[[0]]]))
