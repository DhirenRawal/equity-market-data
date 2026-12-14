# Calculation notes

## Session grid

`calendar.py` derives completed XNYS sessions from the configured interval, with
an exclusive end date and a 30-minute post-close buffer. META and ABBV have
explicit coverage starts. Missing observations within expected coverage remain
NaN; weekends and exchange holidays are outside the grid.

## Source normalization and validation

`ingest.py` retrieves symbols separately with bounded retries. Empty responses and
missing schema fields are failures. Provider Close and Adj Close are retained as
separate fields. `validate.py` checks session coverage, row keys, numeric values,
OHLC relationships, volume, and corporate actions before publication.

The saved empirical snapshot has no quality flags. Tests use synthetic inputs
and injected failures to check the error paths; these are not observed provider
incidents.

## Returns and drawdowns

Simple return is adjusted close divided by the preceding session's adjusted close,
minus one. Log return is the difference in log adjusted close. Adjusted prices of
100, 110, and 99 imply returns of 10% and -10%, a cumulative return of -1%, and a
final drawdown of -10% relative to the observed peak of 110.

A missing session price makes both adjacent one-session returns unavailable.
Default rolling volatility requires 21 consecutive valid log returns, equivalent
to 22 consecutive observed prices. Drawdown is measured against the highest
observed adjusted price since sample start.

## Snapshot identity

`data/latest.json` selects the last successful run. `read_latest` verifies the
recorded artifact hashes before the features are loaded. Manifests record
configuration, package versions, source retrieval time when available, and
processing time. Failed validation leaves the previous pointer unchanged.

The original download and its reprocessed snapshot are both retained. The current
manifest records the original retrieval time and input hash. Reprocessing does
not add market observations.

## Estimation

Tail frequencies use each security's full-sample mean and standard deviation.
Ljung-Box diagnostics assess autocorrelations through lag 20; lag-5/10 checks are
exploratory. ARCH diagnostics use 10 lags of squared demeaned returns.
Benjamini-Hochberg adjustments are applied separately across tickers for each
primary diagnostic family. Reported effect sizes and benchmark subperiod results
accompany the p-values.

Risk summaries use individual available histories. Correlation matrices and
stress-period comparisons use complete common dates. Rolling benchmark
correlations use 63 valid sessions. Equal-weight basket returns assume daily
rebalancing and exclude costs.

The universe contains current survivors. Price histories are revised provider
data rather than point-in-time records. Asymptotic diagnostic p-values require
care under dependence, changing variance, and heavy tails. The analysis has no
held-out forecast evaluation or costed strategy backtest.
