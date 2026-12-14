from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.graphics.tsaplots import plot_acf
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.stats.multitest import multipletests

from .config import Config
from .storage import read_latest, write_json

STRESS_PERIODS = {
    "2017 comparison": ("2017-01-01", "2018-01-01"),
    "COVID selloff": ("2020-02-19", "2020-03-24"),
    "2022 calendar year": ("2022-01-01", "2023-01-01"),
}
COLOR = "#245a73"


def return_panel(features):
    return features.pivot(index="date", columns="ticker", values="return").sort_index()


def risk_summary(features, config):
    panel = return_panel(features)
    benchmark = panel[config.benchmark]
    rf_daily = (1 + config.risk_free_annual) ** (1 / config.annualization) - 1
    rows = []
    for ticker, group in features.groupby("ticker", sort=True):
        r = panel[ticker].dropna()
        prices = group.set_index("date").adjusted_close.dropna()
        valid_prices = prices.gt(0) & np.isfinite(prices)
        prices = prices.loc[valid_prices]
        years = (prices.index[-1] - prices.index[0]).days / 365.25 if len(prices) > 1 else 0
        cagr = (prices.iloc[-1] / prices.iloc[0]) ** (1 / years) - 1 if years else np.nan
        vol = r.std(ddof=1) * np.sqrt(config.annualization)
        excess = r - rf_daily
        sharpe = excess.mean() / excess.std(ddof=1) * np.sqrt(config.annualization)
        aligned = pd.concat(
            [panel[ticker].rename("stock"), benchmark.rename("benchmark")], axis=1
        ).dropna()
        beta = (
            aligned.stock.cov(aligned.benchmark) / aligned.benchmark.var()
            if len(aligned) > 1 and aligned.benchmark.var() > 0
            else np.nan
        )
        rows.append(
            {
                "ticker": ticker,
                "sector": config.instruments[ticker]["sector"],
                "first_price": str(prices.index.min().date()),
                "last_price": str(prices.index.max().date()),
                "n_returns": len(r),
                "cagr": cagr,
                "annualized_arithmetic_mean": r.mean() * config.annualization,
                "annualized_volatility": vol,
                "sharpe_zero_rf" if rf_daily == 0 else "sharpe": sharpe,
                "max_drawdown": group.drawdown.min(),
                "beta_to_benchmark": beta,
            }
        )
    return pd.DataFrame(rows).set_index("ticker")


def distribution_diagnostics(panel, lag=20):
    rows = []
    for ticker in panel:
        series = panel[ticker]
        r = series.dropna()
        if len(r) < max(60, lag + 5) or r.std() == 0:
            continue
        standardized = (r - r.mean()) / r.std(ddof=1)
        jb = stats.jarque_bera(r)
        # Do not compress interior missing sessions into adjacent days for time-series tests.
        interior = series.loc[r.index[0] : r.index[-1]]
        contiguous = interior.notna().all()
        row = {
            "ticker": ticker,
            "n": len(r),
            "skewness": r.skew(),
            "excess_kurtosis": r.kurt(),
            "jb_statistic": jb.statistic,
            "jb_pvalue": jb.pvalue,
            "tail_3sigma_fraction": standardized.abs().gt(3).mean(),
            "normal_3sigma_fraction": 2 * stats.norm.sf(3),
            "time_tests_skipped_for_gaps": not contiguous,
        }
        if contiguous:
            centered = r - r.mean()
            lb = acorr_ljungbox(centered, lags=[5, 10, lag], return_df=True)
            for k in [5, 10, lag]:
                row[f"lb_return_p_lag{k}"] = lb.loc[k, "lb_pvalue"]
            row["return_acf_lag1"] = centered.autocorr(1)
            row["max_abs_return_acf_1_20"] = max(
                abs(centered.autocorr(k)) for k in range(1, lag + 1)
            )
            row["lb_squared_pvalue"] = acorr_ljungbox(
                centered**2, lags=[lag], return_df=True
            ).lb_pvalue.iloc[0]
            row["arch_pvalue"] = het_arch(centered.to_numpy(), nlags=10, result_object=False)[1]
        else:
            for key in [
                "lb_return_p_lag5",
                "lb_return_p_lag10",
                f"lb_return_p_lag{lag}",
                "lb_squared_pvalue",
                "arch_pvalue",
            ]:
                row[key] = np.nan
            row["return_acf_lag1"] = np.nan
            row["max_abs_return_acf_1_20"] = np.nan
        rows.append(row)
    table = pd.DataFrame(rows).set_index("ticker")
    # Separate cross-ticker families; auxiliary lag-5/10 tests remain exploratory.
    for column in ["jb_pvalue", f"lb_return_p_lag{lag}", "lb_squared_pvalue", "arch_pvalue"]:
        valid = table[column].notna()
        table[column + "_bh"] = np.nan
        if valid.any():
            table.loc[valid, column + "_bh"] = multipletests(
                table.loc[valid, column], method="fdr_bh"
            )[1]
    return table


def dependence_sensitivity(panel, benchmark):
    periods = {
        "2010–2019": ("2010-01-01", "2020-01-01"),
        "2020": ("2020-01-01", "2021-01-01"),
        "2021 onward": ("2021-01-01", "2100-01-01"),
    }
    rows = []
    for label, (start, end) in periods.items():
        sample = panel.loc[(panel.index >= start) & (panel.index < end), [benchmark]]
        if sample[benchmark].notna().sum() < 60:
            continue
        d = distribution_diagnostics(sample).iloc[0]
        rows.append(
            {
                "period": label,
                "n_returns": int(d.n),
                "return_acf_lag1": d.return_acf_lag1,
                "max_abs_return_acf_1_20": d.max_abs_return_acf_1_20,
                "lb_return_p_lag20": d.lb_return_p_lag20,
            }
        )
    return pd.DataFrame(rows)


def correlation_periods(panel, benchmark):
    stocks = panel.drop(columns=benchmark)
    rows = []
    for label, (start, end) in STRESS_PERIODS.items():
        # Common-date panel; explicitly report the number of overlapping observations.
        sample = stocks.loc[(stocks.index >= start) & (stocks.index < end)].dropna()
        n_stocks = sample.shape[1]
        correlation = sample.corr()
        values = correlation.to_numpy()[np.triu_indices(n_stocks, k=1)]
        portfolio = sample.mean(axis=1)
        rows.append(
            {
                "period": label,
                "start_inclusive": start,
                "end_exclusive": end,
                "common_sessions": len(sample),
                "stocks": n_stocks,
                "mean_pairwise_correlation": np.nanmean(values) if len(sample) > 2 else np.nan,
                "daily_equal_weight_volatility": portfolio.std(ddof=1),
                "mean_stock_daily_volatility": sample.std(ddof=1).mean(),
            }
        )
    return pd.DataFrame(rows).set_index("period")


def make_figures(features, config, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 130}
    )
    panel = return_panel(features)
    r = panel[config.benchmark].dropna()

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].hist(r, bins=100, density=True, color=COLOR, alpha=0.8)
    x = np.linspace(r.min(), r.max(), 500)
    axes[0].plot(x, stats.norm.pdf(x, r.mean(), r.std()), color="#b05c35", label="Fitted normal")
    axes[0].set(
        xlabel="Daily adjusted return",
        ylabel="Density",
        title=f"{config.benchmark}: return distribution",
    )
    axes[0].legend(frameon=False)
    stats.probplot(r, dist="norm", plot=axes[1])
    axes[1].set_title("Normal Q–Q plot")
    fig.tight_layout()
    fig.savefig(output / "return_distribution.png")
    plt.close(fig)

    benchmark = features.loc[features.ticker.eq(config.benchmark)].set_index("date")
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), gridspec_kw={"height_ratios": [1.2, 1]})
    benchmark.volatility_annualized.plot(ax=axes[0], color=COLOR, linewidth=0.9)
    axes[0].set(
        title=f"{config.benchmark}: trailing {config.volatility_window}-session volatility",
        ylabel="Annualized volatility",
        xlabel="",
    )
    if panel.loc[r.index[0] : r.index[-1], config.benchmark].notna().all():
        plot_acf((r - r.mean()) ** 2, lags=40, ax=axes[1], zero=False, color=COLOR)
    else:
        axes[1].text(
            0.1, 0.5, "ACF omitted: interior missing sessions", transform=axes[1].transAxes
        )
    axes[1].set(title="Autocorrelation of squared returns", xlabel="Lag (sessions)")
    fig.tight_layout()
    fig.savefig(output / "volatility_clustering.png")
    plt.close(fig)

    tickers = sorted(config.tickers, key=lambda t: (config.instruments[t]["sector"], t))
    correlation = panel[tickers].dropna().corr()
    fig, axis = plt.subplots(figsize=(10, 9))
    im = axis.imshow(correlation, vmin=-1, vmax=1, cmap="RdBu_r")
    axis.set_xticks(range(len(tickers)), tickers, rotation=90, fontsize=7)
    axis.set_yticks(range(len(tickers)), tickers, fontsize=7)
    axis.set_title("Daily return correlation · common dates · sorted by sector")
    fig.colorbar(im, ax=axis, shrink=0.8, label="Pearson correlation")
    fig.tight_layout()
    fig.savefig(output / "correlation.png")
    plt.close(fig)

    rolling = panel.apply(lambda x: x.rolling(63, min_periods=63).corr(panel[config.benchmark]))
    rolling = rolling.drop(columns=config.benchmark)
    fig, axis = plt.subplots(figsize=(11, 4))
    axis.fill_between(
        rolling.index,
        rolling.quantile(0.25, axis=1),
        rolling.quantile(0.75, axis=1),
        color=COLOR,
        alpha=0.18,
        label="Cross-stock interquartile range",
    )
    axis.plot(rolling.index, rolling.median(axis=1), color=COLOR, linewidth=0.9, label="Median")
    axis.set(
        title=f"63-session rolling correlation to {config.benchmark}",
        ylabel="Correlation",
        ylim=(-1, 1),
    )
    axis.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(output / "rolling_correlation.png")
    plt.close(fig)

    summary = risk_summary(features, config)
    fig, axis = plt.subplots(figsize=(9, 6))
    offsets = {"DIS": (4, -11), "CVX": (4, 9), "GS": (4, 5)}
    for ticker, row in summary.iterrows():
        axis.scatter(row.annualized_volatility, row.cagr, color=COLOR, s=22)
        axis.annotate(
            ticker,
            (row.annualized_volatility, row.cagr),
            xytext=offsets.get(ticker, (3, 3)),
            textcoords="offset points",
            fontsize=7,
        )
    axis.set(
        xlabel="Annualized daily volatility",
        ylabel="CAGR",
        title="Historical risk and return · individual available histories",
    )
    fig.tight_layout()
    fig.savefig(output / "risk_return.png")
    plt.close(fig)

    stock_panel = panel.drop(columns=config.benchmark)
    common = stock_panel.dropna()
    wealth = (1 + common.mean(axis=1)).cumprod()
    market = (1 + panel.loc[common.index, config.benchmark]).cumprod()
    fig, axis = plt.subplots(figsize=(11, 4))
    (wealth / wealth.cummax().clip(lower=1) - 1).plot(
        ax=axis, color=COLOR, label="Daily equal-weight basket"
    )
    (market / market.cummax().clip(lower=1) - 1).plot(
        ax=axis, color="#b05c35", label=config.benchmark, alpha=0.8
    )
    axis.set(title="Common-sample drawdowns · gross of costs", ylabel="Drawdown", xlabel="")
    axis.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(output / "drawdowns.png")
    plt.close(fig)


def write_memo(output, manifest, summary, diagnostics, stress, panel, sensitivity):
    benchmark = manifest["config"]["benchmark"]
    d = diagnostics.loc[benchmark]
    fraction = d.tail_3sigma_fraction
    normal = d.normal_3sigma_fraction
    stocks = diagnostics.drop(index=benchmark)
    significant = int(stocks.lb_return_p_lag20_bh.lt(0.05).sum())
    tested = int(stocks.lb_return_p_lag20_bh.notna().sum())
    lines = [
        "# Daily equity returns: empirical notes",
        "",
        f"Snapshot `{manifest['run_id']}`. Source: **{manifest['source']}**. "
        f"Source retrieval: {manifest.get('retrieved_at_utc') or 'not recorded for this input'}. "
        f"Processed {manifest['created_at_utc']}. "
        f"Requested sessions: {manifest['session_start']} through {manifest['session_end']}.",
        "",
        "## Results",
        "",
        f"**Tails.** For {benchmark}, {fraction:.2%} of valid daily returns fall more than three "
        f"sample standard deviations from the sample mean, versus {normal:.2%} under a normal "
        f"reference distribution ({fraction / normal:.1f} times the reference frequency). "
        f"Sample excess kurtosis is {d.excess_kurtosis:.2f}. These are descriptive sample estimates, "
        "not estimates of tomorrow's conditional tail probability.",
        "",
        f"**Dependence.** The {benchmark} lag-20 Ljung–Box p-value on returns is "
        f"{d.lb_return_p_lag20:.3g}; on squared demeaned returns it is {d.lb_squared_pvalue:.3g}. "
        f"Across stocks, {significant} of {tested} primary return-dependence tests have "
        "Benjamini–Hochberg adjusted p-values below 0.05. "
        "These tests examine specified linear dependence, not every form of predictability. "
        "Their reference p-values are conventional asymptotic diagnostics; heteroskedasticity "
        "and heavy tails limit strong inference.",
        "",
        f"For scale, {benchmark}'s full-sample lag-1 return autocorrelation is "
        f"{d.return_acf_lag1:.3f}. The following subperiod check separates statistical "
        "significance from effect size and stability. Subperiod p-values are exploratory "
        "and are not corrected across these windows.",
        "",
        "| Benchmark subperiod | Returns | Lag-1 return ACF | Largest absolute ACF, lags 1–20 | Ljung–Box p-value |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in sensitivity.itertuples(index=False):
        lines.append(
            f"| {row.period} | {row.n_returns} | {row.return_acf_lag1:.3f} "
            f"| {row.max_abs_return_acf_1_20:.3f} | {row.lb_return_p_lag20:.3g} |"
        )
    lines += [
        "",
        "**Dependence under stress.** Periods were defined in the analysis code before inspecting "
        "this output. Each calculation uses complete common-date observations across stocks.",
        "",
        "| Period | Sessions | Mean pairwise correlation | Basket daily vol | Mean stock daily vol |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, row in stress.iterrows():
        lines.append(
            f"| {label} | {int(row.common_sessions)} | {row.mean_pairwise_correlation:.3f} "
            f"| {row.daily_equal_weight_volatility:.2%} | {row.mean_stock_daily_volatility:.2%} |"
        )
    lines += [
        "",
        "A smaller basket volatility than average stock volatility indicates a diversification "
        "benefit in this sample. It does not prevent joint losses. The short COVID window has "
        "far fewer observations than the other periods; the correlations are descriptive, "
        "not a causal crisis effect or a controlled comparison.",
        "",
        "## Scope",
        "",
        f"{len(summary) - 1} selected surviving stocks and {benchmark}. The common stock panel "
        f"has {len(panel.drop(columns=benchmark).dropna()):,} complete sessions. "
        "Individual risk summaries use different available histories; coverage dates "
        "and observation counts are reported in risk_summary.csv.",
        "",
        "The equal-weight basket is reset daily, is gross of costs and has no historical "
        "index-membership claim. All series are USD provider data. Adjusted returns use "
        "the provider's adjustment conventions; dividends are not added a second time.",
        "",
        "## Limits",
        "",
        "The universe is chosen from current survivors. Downloaded history can be revised "
        "and is not a point-in-time database. Sector labels are current descriptive labels. "
        "Normality and serial-dependence tests are diagnostics, not evidence of a tradable "
        "edge. Missing sessions are preserved; time-series tests are skipped if a ticker "
        "has an interior return gap. Multiple-testing correction is applied within each "
        "cross-ticker primary test family; auxiliary lag-5/10 tests are exploratory.",
        "",
    ]
    Path(output, "research_notes.md").write_text("\n".join(lines))


def analyze(data_dir, output):
    path, manifest = read_latest(data_dir)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    config = Config(**manifest["config"])
    features = pd.read_parquet(path / "features.parquet")
    panel = return_panel(features)
    summary = risk_summary(features, config)
    diagnostics = distribution_diagnostics(panel)
    if config.benchmark not in diagnostics.index:
        raise ValueError("Analysis requires at least 60 valid benchmark returns")
    stress = correlation_periods(panel, config.benchmark)
    sensitivity = dependence_sensitivity(panel, config.benchmark)
    summary.to_csv(output / "risk_summary.csv")
    diagnostics.to_csv(output / "diagnostics.csv")
    stress.to_csv(output / "stress_comparison.csv")
    sensitivity.to_csv(output / "dependence_sensitivity.csv", index=False)
    panel.dropna().corr().to_csv(output / "correlation_common_dates.csv")
    make_figures(features, config, output / "figures")
    write_memo(output, manifest, summary, diagnostics, stress, panel, sensitivity)
    write_json(
        output / "analysis_manifest.json",
        {
            "run_id": manifest["run_id"],
            "source": manifest["source"],
            "input_features_sha256": manifest["artifacts"]["features.parquet"],
            "analysis_scope": "Full-sample descriptive statistics; costs excluded from the daily equal-weight basket.",
        },
    )
    return summary, diagnostics, stress
