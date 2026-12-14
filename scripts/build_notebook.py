"""Write the notebook source; execution is a separate, explicit step."""

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
cells = [
    md("""# Daily equity returns

Daily adjusted returns for 30 US equities and SPY, covering 2010–2026 with
instrument-specific coverage starts. The analysis measures tail frequencies,
serial dependence, cross-stock correlations, and historical risk.

The universe contains current survivors and uses current sector labels. Statistics
use the full available sample; they are descriptive rather than held-out forecasts.
Data fields and estimation conventions are documented in `docs/data_dictionary.md`
and `docs/decisions.md`."""),
    code("""from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats
from IPython.display import display, Markdown, Image
from market_data.config import Config
from market_data.storage import read_latest
from market_data.analysis import (
    return_panel, risk_summary, distribution_diagnostics,
    correlation_periods, dependence_sensitivity, make_figures,
)

ROOT = Path.cwd()
if not (ROOT / 'config.yaml').exists():
    ROOT = ROOT.parent
if not (ROOT / 'config.yaml').exists():
    raise FileNotFoundError('Start Jupyter in the repository or notebooks directory.')
snapshot, manifest = read_latest(ROOT / 'data')
config = Config(**manifest['config'])
features = pd.read_parquet(snapshot / 'features.parquet')
panel = return_panel(features)
display(Markdown(
    f"**Source:** {manifest['source']}  \\n"
    f"**Snapshot:** `{manifest['run_id']}`  \\n"
    f"**Source retrieval:** {manifest.get('retrieved_at_utc') or 'not recorded'}  \\n"
    f"**Processed:** {manifest['created_at_utc']}  \\n"
    f"**Sessions:** {manifest['session_start']} to {manifest['session_end']}"
))
display(features.head())"""),
    md("""## 1. Data coverage

Coverage is measured against completed XNYS sessions. Prelisting coverage starts
are specified in the configuration. Missing sessions remain missing; no prices
are filled. An initial unavailable return and volatility warmup are expected.
Warnings do not automatically remove observations."""),
    code("""quality = json.loads((snapshot / 'quality.json').read_text())
coverage = pd.read_csv(snapshot / 'coverage.csv')
issues = pd.read_csv(snapshot / 'issues.csv')
display(pd.DataFrame([{
    'published': quality['passed'], 'source_rows': quality['raw_rows'],
    'expected_rows': quality['expected_rows'], 'instruments': len(config.tickers),
    'warning_or_error_rows': len(issues),
}]))
display(coverage)
display(issues.head(15))"""),
    md("""## 2. Return distribution

Tail frequencies are measured separately for each security relative to its sample
mean and standard deviation. The normal reference probability is 0.27% beyond
three standard deviations. Jarque–Bera p-values use an asymptotic reference;
serial dependence and time-varying variance affect that approximation."""),
    code("""diagnostics = distribution_diagnostics(panel)
tail_columns = ['n', 'skewness', 'excess_kurtosis', 'tail_3sigma_fraction',
                'normal_3sigma_fraction', 'jb_pvalue_bh']
display(diagnostics[tail_columns].round(6))
make_figures(features, config, ROOT / 'reports' / 'figures')
display(Image(filename=str(ROOT / 'reports/figures/return_distribution.png')))
d = diagnostics.loc[config.benchmark]
display(Markdown(
    f"For **{config.benchmark}**, the observed three-sigma frequency is "
    f"**{d.tail_3sigma_fraction:.2%}**, compared with "
    f"**{d.normal_3sigma_fraction:.2%}** under the normal reference. "
    f"Sample excess kurtosis is **{d.excess_kurtosis:.2f}**."
))"""),
    md("""## 3. Serial dependence

Primary lag: 20 sessions. Lag-5/10 results are exploratory. Primary p-values are
adjusted across tickers separately for each diagnostic family using
Benjamini–Hochberg. Ljung–Box tests assess the specified autocorrelations;
zero autocorrelation does not imply independence. Results are descriptive tests,
with no strategy-return estimate. Time-series diagnostics are skipped for
interior return gaps."""),
    code("""display(diagnostics[['lb_return_p_lag20_bh', 'lb_squared_pvalue_bh',
                     'arch_pvalue_bh', 'time_tests_skipped_for_gaps']])
display(diagnostics[['return_acf_lag1', 'max_abs_return_acf_1_20']].round(4))
display(dependence_sensitivity(panel, config.benchmark))
display(Image(filename=str(ROOT / 'reports/figures/volatility_clustering.png')))
stocks = diagnostics.drop(index=config.benchmark)
display(pd.DataFrame({
    'primary_test': ['Return Ljung–Box (20)', 'Squared-return Ljung–Box (20)', 'ARCH (10)'],
    'stocks_adjusted_p_below_0.05': [
        int(stocks.lb_return_p_lag20_bh.lt(.05).sum()),
        int(stocks.lb_squared_pvalue_bh.lt(.05).sum()),
        int(stocks.arch_pvalue_bh.lt(.05).sum()),
    ],
}))"""),
    md("""## 4. Cross-stock correlations

The heatmap uses complete common dates and is ordered by current sector labels.
Rolling correlations require 63 valid sessions. The shaded band summarizes
variation across stocks; it is not a confidence interval."""),
    code("""common = panel.dropna()
display(pd.DataFrame([{'first_common_session': common.index.min(),
                       'last_common_session': common.index.max(),
                       'common_sessions': len(common)}]))
display(Image(filename=str(ROOT / 'reports/figures/correlation.png')))
display(Image(filename=str(ROOT / 'reports/figures/rolling_correlation.png')))"""),
    md("""## 5. Stress periods

The comparison uses 2017, the February 19–March 23, 2020 selloff, and calendar
2022. These periods are fixed in the analysis code. Sample lengths differ
substantially, so these correlations are window-specific descriptive estimates
with different estimation uncertainty.

The equal-weight basket is rebalanced daily and is gross of costs."""),
    code("""stress = correlation_periods(panel, config.benchmark)
display(stress.round(4))
display(Image(filename=str(ROOT / 'reports/figures/drawdowns.png')))"""),
    md("""## 6. Risk and return

CAGR is calculated from endpoint adjusted prices and elapsed calendar years.
Volatility and the Sharpe convention use 252 sessions. The configured annual
risk-free rate is converted to a daily rate; the default is explicitly zero.
Beta uses matched stock and benchmark returns.

Individual histories differ in length. The table reports coverage dates and
observation counts alongside each estimate."""),
    code("""summary = risk_summary(features, config)
display(summary.round(4))
display(Image(filename=str(ROOT / 'reports/figures/risk_return.png')))"""),

]
notebook = nbf.v4.new_notebook(cells=cells)
notebook.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.12"},
}
nbf.write(notebook, ROOT / "notebooks/eda.ipynb")
