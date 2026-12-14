from dataclasses import dataclass

import numpy as np
import pandas as pd

from .ingest import ACTION_COLUMNS, PRICE_COLUMNS, RAW_COLUMNS


@dataclass
class ValidationResult:
    clean: pd.DataFrame
    issues: pd.DataFrame
    coverage: pd.DataFrame

    @property
    def passed(self):
        return self.issues.empty or not self.issues.severity.eq("error").any()


def _longest_run(mask):
    groups = mask.ne(mask.shift()).cumsum()
    return int(mask.groupby(groups).sum().max()) if len(mask) else 0


def validate(raw, config, sessions):
    """Align expected sessions; preserve gaps. Hard errors prevent publication."""
    issues, coverage, clean_frames = [], [], []

    def add(severity, check, ticker=None, date=None, detail=""):
        issues.append(
            {"severity": severity, "check": check, "ticker": ticker, "date": date, "detail": detail}
        )

    missing_columns = set(RAW_COLUMNS) - set(raw.columns)
    if missing_columns:
        add("error", "schema", detail=f"missing columns: {sorted(missing_columns)}")
        return ValidationResult(pd.DataFrame(), pd.DataFrame(issues), pd.DataFrame())
    raw = raw.copy()
    raw["date"] = pd.to_datetime(raw.date, errors="coerce")
    bad_date = raw.date.isna()
    for index in raw.index[bad_date]:
        add("error", "invalid_date", detail=f"input row {index}")
    if bad_date.any():
        raw = raw.loc[~bad_date].copy()
    for ticker in set(raw.ticker) - set(config.tickers):
        add("error", "unexpected_ticker", ticker)
    for column in [*PRICE_COLUMNS, *ACTION_COLUMNS]:
        parsed = pd.to_numeric(raw[column], errors="coerce")
        bad_numeric = raw[column].notna() & parsed.isna()
        for row in raw.loc[bad_numeric, ["ticker", "date"]].itertuples(index=False):
            add("error", "nonnumeric", row.ticker, row.date, column)
        raw[column] = parsed
    duplicates = raw.duplicated(["date", "ticker"], keep=False)
    for row in raw.loc[duplicates, ["ticker", "date"]].itertuples(index=False):
        add("error", "duplicate_key", row.ticker, row.date)
    # A provisional frame makes the failure report inspectable; it will never be published.
    raw = raw.drop_duplicates(["date", "ticker"], keep="first")

    for ticker in config.tickers:
        expected = sessions[sessions >= pd.Timestamp(config.instrument_start(ticker))]
        observed = raw.loc[raw.ticker.eq(ticker)].sort_values("date").set_index("date")
        outside = observed.index.difference(expected)
        for date in outside:
            add("error", "outside_expected_sessions", ticker, date)
        frame = observed.reindex(expected)
        frame["ticker"] = ticker
        frame["sector"] = config.instruments[ticker]["sector"]
        absent = ~frame.index.isin(observed.index)
        prices = frame[PRICE_COLUMNS[:-1]]
        missing_price = prices.isna().any(axis=1)
        invalid_finite = prices.notna() & ~np.isfinite(prices)
        invalid_sign = prices.le(0)
        bad_ohlc = (
            frame.high.lt(frame.low - 1e-6 * frame.low.abs())
            | frame.open.gt(frame.high + 1e-6 * frame.high.abs())
            | frame.open.lt(frame.low - 1e-6 * frame.low.abs())
            | frame.provider_close.gt(frame.high + 1e-6 * frame.high.abs())
            | frame.provider_close.lt(frame.low - 1e-6 * frame.low.abs())
        )
        for check, mask in [
            ("nonfinite_price", invalid_finite.any(axis=1)),
            ("nonpositive_price", invalid_sign.any(axis=1)),
            ("invalid_ohlc", bad_ohlc),
            (
                "invalid_volume",
                frame.volume.lt(0) | (frame.volume.notna() & ~np.isfinite(frame.volume)),
            ),
            (
                "invalid_action",
                frame[ACTION_COLUMNS].lt(0).any(axis=1)
                | (frame[ACTION_COLUMNS].notna() & ~np.isfinite(frame[ACTION_COLUMNS])).any(axis=1),
            ),
        ]:
            for date in frame.index[mask]:
                add("error", check, ticker, date)
        for check, mask in [
            ("absent_session", absent),
            ("missing_price", missing_price),
            ("missing_volume", frame.volume.isna()),
            ("zero_volume", frame.volume.eq(0)),
        ]:
            for date in frame.index[mask]:
                add("warning", check, ticker, date)
        usable = ~missing_price & ~invalid_finite.any(axis=1) & ~invalid_sign.any(axis=1)
        if not usable.any():
            add("error", "unusable_ticker", ticker)
        fraction = float(missing_price.mean()) if len(frame) else 1.0
        longest = _longest_run(missing_price)
        if fraction > config.max_missing_fraction or longest > config.max_missing_run:
            add(
                "error",
                "coverage_limit",
                ticker,
                detail=f"missing_fraction={fraction:.6f}, longest_missing_run={longest}",
            )
        frame["price_missing"] = missing_price
        frame["source_row_present"] = ~absent
        returns = frame.adjusted_close.pct_change(fill_method=None)
        for date in frame.index[returns.abs().gt(config.extreme_return)]:
            add("warning", "extreme_return", ticker, date, f"return={returns.loc[date]:.6f}")
        same = frame.provider_close.eq(frame.provider_close.shift()) & frame.provider_close.notna()
        run = same.groupby((~same).cumsum()).cumsum() + 1
        frame["stale_price"] = run.ge(config.stale_sessions) & same
        for date in frame.index[frame.stale_price]:
            add("warning", "repeated_close", ticker, date)
        coverage.append(
            {
                "ticker": ticker,
                "expected_sessions": len(frame),
                "usable_sessions": int(usable.sum()),
                "missing_fraction": fraction,
                "longest_missing_run": longest,
            }
        )
        clean_frames.append(frame.rename_axis("date").reset_index())
    clean = pd.concat(clean_frames, ignore_index=True).sort_values(["ticker", "date"])
    issue_frame = pd.DataFrame(issues, columns=["severity", "check", "ticker", "date", "detail"])
    return ValidationResult(clean.reset_index(drop=True), issue_frame, pd.DataFrame(coverage))
