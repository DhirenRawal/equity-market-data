# Data dictionary

Daily bars represent regular US trading sessions. Currency: USD. Session labels
are timezone-naive local dates. Retrieval timestamps are UTC. The configured end
date is exclusive. XNYS sessions are used as a common calendar for this selected
US equity sample; instrument-specific suspensions are not inferred from it.

## Stored source snapshot

`raw.parquet` is the normalized provider response, not a claim to original exchange
ticks. It is captured before local quality filtering, with no forward/back fill,
winsorization, or automatic repair. Fields outside the documented schema are not
retained. ETF capital-gain distributions are not ingested; SPY is the only fund
in the configured universe.

| Column | Meaning |
|---|---|
| date | Regular-session label; datetime64[ns] |
| ticker | Provider symbol; paired with date as the row key |
| open, high, low | Provider OHLC convention, `auto_adjust=False` |
| provider_close | Provider Close; not described as untouched historical traded price |
| adjusted_close | Provider Adj Close; used for adjusted-return estimates |
| volume | Provider share-volume convention; not transformed locally |
| dividends | Provider cash-dividend amount on the reported event date |
| stock_splits | Provider split ratio on the reported event date; zero means no event |

Yahoo can already adjust parts of its historical OHLC/volume representation for
splits. `auto_adjust=False` does not turn it into a point-in-time transaction
database. Returns are ratios of adjusted close, with no additional dividend
cash flow. Price adjustments follow the provider's conventions; there is no
independent corporate-action reconstruction.

## Clean session grid and features

| Column | Definition / availability |
|---|---|
| sector | Fixed descriptive label in config; not historical sector membership |
| source_row_present | Whether a normalized source row existed for the session |
| price_missing | At least one OHLC or adjusted-close value is missing |
| stale_price | Repeated provider close reaches configured run length; review flag |
| return | Adjusted close / previous expected session's adjusted close minus 1 |
| log_return | Log adjusted close minus previous expected session's log adjusted close |
| volatility_annualized | Sample std (ddof=1) of 21 consecutive valid log returns × sqrt(252), by default |
| drawdown | Adjusted close / maximum observed adjusted close since sample start minus 1 |
| feature_ready | Rolling volatility is available; not a guarantee all downstream requirements hold |

The volatility window and annualization are recorded in each run manifest.
First returns and volatility warmup observations are NaN.
After a missing price, both adjacent one-session returns are unavailable.
Drawdown is relative to observed peaks; a missing price can conceal a true peak.
Features incorporating a session close are available after that close, never at
the same session's open. Volume is not required to compute price returns.

## Quality and provenance files

- `issues.csv`: severity, check, ticker, session date, detail. A row may have several issues.
- `coverage.csv`: expected/usable sessions, missing-price fraction, longest missing run.
- `quality.json`: counts by check; counts are issue counts, not unique rejected observations.
- `manifest.json`: configuration, source, time, package versions, and file SHA-256 hashes.
- `revisions.json`: exact changed-value counts on overlapping ticker/date keys versus the previous successful run. These flag revisions; they do not diagnose their cause.

## Research summary conventions

CAGR: `(last_adjusted / first_adjusted) ** (365.25 / elapsed_days) - 1`.
Annualized arithmetic mean: mean available daily simple return × 252.
Annualized volatility: sample standard deviation of daily simple returns × sqrt(252).
Sharpe: mean daily excess return / its sample std × sqrt(252). Default risk-free
rate is explicitly zero; a configured annual constant is compounded to a daily rate.
The square-root annualization is a convention, not a claim of independent returns.
Beta: matched-date covariance(stock, benchmark) / variance(benchmark).
Maximum drawdown uses the adjusted-price path and the available sample.
