# Methodology and data handling

## Full-history refreshes

This sample is small enough to fetch daily history in full. Adjusted prices and
older provider observations can change. Appending only new dates risks joining
different adjustment bases. Each successful refresh replaces the logical snapshot
as a unit, but previous run directories are retained. Overlapping values are
compared with the previous successful snapshot. Refreshes replace full histories;
there is no incremental-append path.

## Publication failures

Missing schema fields, duplicate keys, unexpected symbols/session labels,
nonnumeric values, nonfinite/nonpositive prices, impossible OHLC ranges, negative
or nonfinite volume/actions, unavailable tickers, and excessive missing coverage
block publication. Duplicate keys block publication, including identical rows,
to preserve visibility of upstream merge errors.

Small missing-price gaps generate warnings and remain missing. More than 1% missing
price sessions or a gap longer than five sessions blocks the default universe.
The missing-price fraction considers OHLC plus adjusted close. Those thresholds
are explicit project policies, not market-wide standards. Zero or missing volume,
large returns, and repeated closes are review warnings. A real large loss remains
in the series. OHLC inequalities allow relative tolerance of 1e-6 for rounding.

## Publication

Every run has its own directory. Raw input, quality results, and configuration
are written before the successful `latest.json` pointer is replaced atomically.
Failed quality runs have a manifest but no published clean/features files. An
unexpected process crash may leave an incomplete unreferenced directory. Readers
verify hashes before using the last successful snapshot. Concurrent writers are
not coordinated; the pipeline supports a single writer. Snapshot directories are
never edited by the pipeline after publication.

Offline replay records its input hash, source label, and processing time. That
processing time is separate from the original vendor retrieval time, which is
recorded in the source snapshot manifest when available.

## Missing observations

Sessions are generated from XNYS, excluding weekends, holidays, and unfinished
sessions. A 30-minute post-close buffer is applied. An absent bar is reintroduced
as an explicit NaN row before features. Prices are never filled. Prelisting start
overrides for META and ABBV are coverage policies. Other starts default to the
requested sample start. Coverage overrides and symbol mappings are explicit
configuration entries; delisted-security recovery is outside the data source.

## Statistics

Each stock is analyzed separately. The main serial-correlation test uses 20 lags,
with 5/10-lag checks marked exploratory. Squared-return tests use demeaned returns;
the ARCH diagnostic uses 10 lags. Benjamini–Hochberg adjustment is applied across
tickers within each primary diagnostic family. Cross-stock dependence and
heteroskedasticity mean these p-values are conventional diagnostics, not precise
evidence of predictability; the FDR correction does not repair a misspecified
reference distribution. A time-series test is skipped if there is an interior
return gap, rather than concatenating nonadjacent sessions. Distributional
summaries use available returns and disclose counts. Risk summaries use individual
available histories; correlation/stress comparisons use complete common dates.

Stress windows are named comparisons, not a causal design. The short 2020 window
and the full-year windows have different estimation uncertainty. No stress period
is selected by searching for the largest observed correlation. A lower portfolio
volatility does not imply protection from a market-wide loss.

## The universe

The universe comprises 30 current surviving US stocks and SPY, with fixed sector
labels. It is not a historical S&P 500 membership sample. Survivor selection,
mergers and ticker continuity, revised adjustments, and unavailable delisted
returns limit historical comparisons. All reported estimates use the full
available sample; there is no held-out forecast evaluation.

## Dependencies and data access

Python 3.12 is the tested runtime. `requirements-lock.txt` pins the tested package
set; `pyproject.toml` describes supported ranges. Yahoo access may be unavailable
or rate-limited. Offline tests do not contact Yahoo. Source data is ignored by Git;
the archive includes a local cache for reproducibility. Market-data redistribution
is subject to provider terms. The synthetic example requires no market data.

## References

- [yfinance download API](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html)
- [yfinance price repair](https://ranaroussi.github.io/yfinance/advanced/price_repair.html)
- [exchange_calendars](https://github.com/gerrymanoim/exchange_calendars)
- [pandas pct_change](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.pct_change.html)
- [statsmodels Ljung–Box](https://www.statsmodels.org/stable/generated/statsmodels.stats.diagnostic.acorr_ljungbox.html)
- [statsmodels ARCH diagnostic](https://www.statsmodels.org/stable/generated/statsmodels.stats.diagnostic.het_arch.html)
- [statsmodels multiple testing](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html)
- Cont (2001), *Empirical properties of asset returns: stylized facts and statistical issues*, DOI: 10.1088/1469-7688/1/2/304.
- Ratliff-Crain et al., *Revisiting Cont's Stylized Facts for Modern Stock Markets*, [arXiv:2311.07738](https://arxiv.org/abs/2311.07738).
