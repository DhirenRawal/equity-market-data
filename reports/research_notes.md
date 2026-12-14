# Daily equity returns: empirical notes

Snapshot `20261213T164929_6e86c512`. Source: **yahoo_finance**. Source retrieval: 2026-12-13T16:44:22.994604+00:00. Processed 2026-12-13T16:49:29.263026+00:00. Requested sessions: 2010-01-04 through 2026-12-11.

## Results

**Tails.** For SPY, 1.48% of valid daily returns fall more than three sample standard deviations from the sample mean, versus 0.27% under a normal reference distribution (5.5 times the reference frequency). Sample excess kurtosis is 11.83. These are descriptive sample estimates, not estimates of tomorrow's conditional tail probability.

**Dependence.** The SPY lag-20 Ljung–Box p-value on returns is 7.28e-32; on squared demeaned returns it is 0. Across stocks, 28 of 30 primary return-dependence tests have Benjamini–Hochberg adjusted p-values below 0.05. These tests examine specified linear dependence, not every form of predictability. Their reference p-values are conventional asymptotic diagnostics; heteroskedasticity and heavy tails limit strong inference.

For scale, SPY's full-sample lag-1 return autocorrelation is -0.103. The following subperiod check separates statistical significance from effect size and stability. Subperiod p-values are exploratory and are not corrected across these windows.

| Benchmark subperiod | Returns | Lag-1 return ACF | Largest absolute ACF, lags 1–20 | Ljung–Box p-value |
|---|---:|---:|---:|---:|
| 2010–2019 | 2515 | -0.042 | 0.077 | 0.000422 |
| 2020 | 253 | -0.319 | 0.351 | 7.62e-30 |
| 2021 onward | 1493 | -0.038 | 0.067 | 0.052 |

**Dependence under stress.** Periods were defined in the analysis code before inspecting this output. Each calculation uses complete common-date observations across stocks.

| Period | Sessions | Mean pairwise correlation | Basket daily vol | Mean stock daily vol |
|---|---:|---:|---:|---:|
| 2017 comparison | 251 | 0.125 | 0.40% | 1.00% |
| COVID selloff | 24 | 0.786 | 4.89% | 5.49% |
| 2022 calendar year | 251 | 0.419 | 1.36% | 2.01% |

A smaller basket volatility than average stock volatility indicates a diversification benefit in this sample. It does not prevent joint losses. The short COVID window has far fewer observations than the other periods; the correlations are descriptive, not a causal crisis effect or a controlled comparison.

## Scope

30 selected surviving stocks and SPY. The common stock panel has 3,507 complete sessions. Individual risk summaries use different available histories; coverage dates and observation counts are reported in risk_summary.csv.

The equal-weight basket is reset daily, is gross of costs and has no historical index-membership claim. All series are USD provider data. Adjusted returns use the provider's adjustment conventions; dividends are not added a second time.

## Limits

The universe is chosen from current survivors. Downloaded history can be revised and is not a point-in-time database. Sector labels are current descriptive labels. Normality and serial-dependence tests are diagnostics, not evidence of a tradable edge. Missing sessions are preserved; time-series tests are skipped if a ticker has an interior return gap. Multiple-testing correction is applied within each cross-ticker primary test family; auxiliary lag-5/10 tests are exploratory.
