from market_data.analysis import distribution_diagnostics, return_panel, risk_summary
from market_data.features import add_features
from market_data.validate import validate


def test_benchmark_beta_is_one(raw, config, sessions):
    features = add_features(validate(raw, config, sessions).clean)
    summary = risk_summary(features, config)
    assert abs(summary.loc["SPY", "beta_to_benchmark"] - 1) < 1e-12


def test_time_series_diagnostics_skip_interior_gaps(raw, config, sessions):
    # Extend the fixture enough for the predeclared minimum observation count.
    import numpy as np
    import pandas as pd

    panel = pd.DataFrame(
        {"AAA": np.random.default_rng(9).normal(0, 0.01, 100)},
        index=pd.bdate_range("2020-01-01", periods=100),
    )
    panel.iloc[50, 0] = np.nan
    diagnostics = distribution_diagnostics(panel)
    assert diagnostics.loc["AAA", "time_tests_skipped_for_gaps"]
    assert pd.isna(diagnostics.loc["AAA", "lb_return_p_lag20"])


def test_panel_does_not_fill_missing_returns(raw, config, sessions):
    features = add_features(validate(raw.drop(index=8), config, sessions).clean)
    panel = return_panel(features)
    assert panel.loc[sessions[8] : sessions[9], "AAA"].isna().all()
