import importlib.metadata
import json
import logging
import uuid
from pathlib import Path

import pandas as pd

from .calendar import sessions_between
from .features import add_features
from .ingest import download_universe
from .storage import sha256, write_json
from .validate import validate

LOGGER = logging.getLogger(__name__)


def revisions_against(previous, current):
    keys = ["date", "ticker"]
    columns = [
        "open",
        "high",
        "low",
        "provider_close",
        "adjusted_close",
        "volume",
        "dividends",
        "stock_splits",
    ]
    joined = previous.merge(current, on=keys, suffixes=("_old", "_new"))
    counts = {}
    for column in columns:
        old, new = joined[column + "_old"], joined[column + "_new"]
        changed = ~(old.eq(new) | (old.isna() & new.isna()))
        counts[column] = int(changed.sum())
    return {"overlapping_rows": len(joined), "changed_values_by_field": counts}


def run_pipeline(config, root, raw=None, source="yahoo_finance", source_details=None, now=None):
    root = Path(root)
    input_provided = raw is not None
    source_details = source_details or {}
    data_dir = root / config.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    created = pd.Timestamp.now(tz="UTC")
    run_id = created.strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:8]
    run_dir = data_dir / "runs" / run_id
    run_dir.mkdir(parents=True)
    failures = {}
    sessions = sessions_between(config.start, config.end, config.calendar, now=now)
    if raw is None:
        if not len(sessions):
            raise ValueError("requested sample contains no completed sessions")
        effective_end = (sessions[-1] + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        raw, failures = download_universe(config, end=effective_end)
    raw = raw.copy()
    if "date" in raw:
        raw["date"] = pd.to_datetime(raw.date)
    raw.to_parquet(run_dir / "raw.parquet", index=False)
    result = validate(raw, config, sessions)
    if failures:
        failure_rows = pd.DataFrame(
            [
                {
                    "severity": "error",
                    "check": "download_failed",
                    "ticker": ticker,
                    "date": None,
                    "detail": message,
                }
                for ticker, message in failures.items()
            ]
        )
        result.issues = pd.DataFrame(
            result.issues.to_dict("records") + failure_rows.to_dict("records")
        )
    if len(sessions) == 0:
        result.issues = pd.concat(
            [
                result.issues,
                pd.DataFrame(
                    [
                        {
                            "severity": "error",
                            "check": "no_completed_sessions",
                            "ticker": None,
                            "date": None,
                            "detail": "requested sample contains no completed sessions",
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )
    result.issues.to_csv(run_dir / "issues.csv", index=False)
    result.coverage.to_csv(run_dir / "coverage.csv", index=False)
    counts = result.issues.groupby(["severity", "check"]).size()
    quality = {
        "passed": result.passed,
        "raw_rows": len(raw),
        "expected_rows": len(result.clean),
        "requested_tickers": config.tickers,
        "checks": [
            {"severity": level, "check": check, "count": int(count)}
            for (level, check), count in counts.items()
        ],
    }
    write_json(run_dir / "quality.json", quality)
    artifacts = ["raw.parquet", "issues.csv", "coverage.csv", "quality.json"]
    if result.passed:
        features = add_features(result.clean, config.volatility_window, config.annualization)
        result.clean.to_parquet(run_dir / "clean.parquet", index=False)
        features.to_parquet(run_dir / "features.parquet", index=False)
        artifacts += ["clean.parquet", "features.parquet"]
    revision_report = None
    pointer = data_dir / "latest.json"
    if pointer.exists():
        previous_id = json.loads(pointer.read_text())["run_id"]
        previous = pd.read_parquet(data_dir / "runs" / previous_id / "raw.parquet")
        if set(previous.columns).issubset(raw.columns):
            revision_report = revisions_against(previous, raw)
            write_json(run_dir / "revisions.json", revision_report)
            artifacts += ["revisions.json"]
    packages = [
        "pandas",
        "numpy",
        "yfinance",
        "pyarrow",
        "exchange-calendars",
        "statsmodels",
        "scipy",
        "matplotlib",
    ]
    manifest = {
        "run_id": run_id,
        "status": "passed" if result.passed else "failed",
        "created_at_utc": created.isoformat(),
        "source": source,
        "retrieved_at_utc": source_details.get("retrieved_at_utc")
        if input_provided
        else created.isoformat(),
        "source_details": source_details,
        "config": config.to_dict(),
        "session_start": str(sessions.min().date()) if len(sessions) else None,
        "session_end": str(sessions.max().date()) if len(sessions) else None,
        "retrieval_policy": "full-history refresh; no append of adjusted series",
        "packages": {name: importlib.metadata.version(name) for name in packages},
        "artifacts": {name: sha256(run_dir / name) for name in artifacts},
    }
    write_json(run_dir / "manifest.json", manifest)
    if result.passed:
        write_json(pointer, {"run_id": run_id})
        LOGGER.info(
            "Published %s: %s rows, %s instruments", run_id, len(result.clean), len(config.tickers)
        )
    else:
        LOGGER.error("Run %s failed validation. Previous successful snapshot is unchanged.", run_id)
    return run_dir, manifest
