import numpy as np


def add_features(clean, window=21, annualization=252):
    """Inputs must contain a unique row for every expected session of each ticker."""
    if clean.duplicated(["ticker", "date"]).any():
        raise ValueError("duplicate ticker/date keys")
    frame = clean.sort_values(["ticker", "date"]).reset_index(drop=True).copy()
    frame["return"] = frame.groupby("ticker").adjusted_close.pct_change(fill_method=None)
    frame["log_return"] = np.log(frame.adjusted_close).groupby(frame.ticker).diff()
    frame["volatility_annualized"] = frame.groupby("ticker").log_return.transform(
        lambda values: (
            values.rolling(window, min_periods=window).std(ddof=1) * np.sqrt(annualization)
        )
    )
    frame["drawdown"] = frame.adjusted_close / frame.groupby("ticker").adjusted_close.cummax() - 1
    frame["feature_ready"] = frame.volatility_annualized.notna()
    return frame
