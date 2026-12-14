# Daily equity data and return diagnostics

Daily data for 30 US stocks and SPY, with return-distribution diagnostics,
serial-dependence tests, correlations, and historical risk estimates. The pipeline
validates source observations against expected trading sessions and stores
versioned Parquet snapshots.

## Results

The source download contains **130,769 rows across 31 instruments**, covering
January 4, 2010 through December 11, 2026, with shorter configured histories for
META and ABBV. All requested sessions were present; no quality flags were raised
in this snapshot. The failure cases are demonstrated with synthetic tests.

- SPY's observed three-sigma daily-return frequency is **1.48%**, compared with
  **0.27%** under a fitted normal reference. Sample excess kurtosis is **11.83**.
- Mean pairwise stock correlation is **0.125 in 2017**, **0.786 in the selected
  2020 selloff window**, and **0.419 in 2022**. These are different-length,
  descriptive windows, rather than a causal comparison.
- The full-sample SPY return-dependence test is significant, but the effect changes
  across periods. Lag-1 return autocorrelation is **−0.319 in 2020** and **−0.038
  from 2021 onward**. The latter period's lag-20 Ljung–Box p-value is **0.052**.
- The equal-weight basket still has lower volatility than average stock volatility
  during the selected selloff. Diversification reduces risk in this sample while
  leaving substantial common market exposure.

The full tables, assumptions, and source snapshot identifier are in
[the research notes](reports/research_notes.md). Results use provider-adjusted
returns, current-survivor selection, and conventional asymptotic diagnostics.
The analysis uses the full sample and does not estimate strategy performance.

![SPY daily-return distribution and normal Q–Q plot](reports/figures/return_distribution.png)

![Trailing volatility and squared-return autocorrelation](reports/figures/volatility_clustering.png)

![Rolling stock correlations to SPY](reports/figures/rolling_correlation.png)

## Installation and execution

Tested with Python 3.12. From the repository directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install -e . --no-deps
python run_pipeline.py --config config.yaml --analyze
```

The last command downloads full histories, validates them, stores a versioned
snapshot, and produces the tables, six figures, and research notes. A failed
quality check returns a nonzero exit code and leaves the previous successful
snapshot available. Run one pipeline process at a time.

The archive includes a local snapshot under the Git-ignored `data/` directory.
Analysis of the saved snapshot requires no Yahoo requests:

```bash
python run_analysis.py --config config.yaml
python scripts/execute_notebook.py
```

[The notebook](notebooks/eda.ipynb) contains saved outputs and supports interactive
execution. `python scripts/execute_notebook.py --in-process` executes the same
cells through IPython without starting a separate kernel.

`pyproject.toml` declares dependency ranges; `requirements-lock.txt` pins the
package versions used for the saved analysis.

## Layout

| Location | Responsibility |
|---|---|
| `config.yaml` | Universe, coverage dates, benchmark, quality thresholds |
| `src/market_data/ingest.py` | Explicit provider options, bounded retries, schema normalization |
| `src/market_data/calendar.py` | Expected completed trading sessions |
| `src/market_data/validate.py` | Quality checks, session grid, coverage report |
| `src/market_data/features.py` | Adjusted returns, rolling volatility, drawdown |
| `src/market_data/pipeline.py` | Full refreshes, revision comparison, publication |
| `src/market_data/storage.py` | Manifests, hashes, verified snapshot reads |
| `src/market_data/analysis.py` | Statistical tables, plots, measured research notes |
| `notebooks/eda.ipynb` | Analysis, tables, and saved figures |
| `tests/` | Offline edge cases and failure-path tests |
| `data/runs/<run_id>/` | Ignored source, clean data, features, quality report, and provenance |

## Data conventions

- Source fields include provider OHLC, adjusted close, volume, dividends, and splits.
- Returns are calculated from adjusted close, without adding dividends again.
- Missing session prices remain NaN. Large returns are flagged rather than removed.
- Full-history refreshes preserve a consistent adjustment basis within each snapshot.
- Manifests record configuration, retrieval time, package versions, and file hashes.
- Coverage uses an exclusive end date and completed exchange sessions.

Definitions and thresholds are in [the data dictionary](docs/data_dictionary.md)
and [methodology notes](docs/decisions.md).

## Tests

```bash
python -m pytest -q
python -m ruff check src tests run_pipeline.py run_analysis.py scripts
```

Tests use synthetic prices and mocked downloads. They cover missing sessions,
invalid OHLC/volume, duplicate keys, ticker separation, split-sensitive returns,
warmup windows, holiday calendars, retry behavior, revision detection, snapshot
tampering, and preservation of a valid snapshot after a failed refresh. GitHub
Actions runs the offline checks; it does not schedule market-data requests.

Offline synthetic example:

```bash
python scripts/make_demo.py
python run_pipeline.py --config examples/config_demo.yaml \
  --input examples/synthetic_prices.parquet --source synthetic_demo
python run_analysis.py --config examples/config_demo.yaml --output ../reports_demo
```

The synthetic example has imposed return patterns and separate data/report paths.
It is used for software checks, not empirical results.

## Scope

The universe contains current survivors and fixed sector labels. Delisted stocks
and historical index membership are absent. Provider histories may be revised;
the snapshots are not point-in-time records. Normality and serial-dependence tests
use conventional asymptotic references under heavy-tailed, heteroskedastic data.
The daily equal-weight basket excludes trading costs. Daily bars provide no
order-book or intraday-fill information.

Source data and Python environments are excluded from Git by `.gitignore`.
Market-data redistribution is subject to the provider's terms.
