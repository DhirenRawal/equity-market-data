import json

import pandas as pd
import pytest

from market_data.pipeline import revisions_against, run_pipeline
from market_data.storage import read_latest


def test_run_is_repeatable_and_reports_revisions(raw, config, tmp_path):
    first, _ = run_pipeline(config, tmp_path, raw=raw, source="synthetic_test", now="2021-01-01")
    second, manifest = run_pipeline(
        config, tmp_path, raw=raw, source="synthetic_test", now="2021-01-01"
    )
    pd.testing.assert_frame_equal(
        pd.read_parquet(first / "features.parquet"), pd.read_parquet(second / "features.parquet")
    )
    revisions = json.loads((second / "revisions.json").read_text())
    assert sum(revisions["changed_values_by_field"].values()) == 0
    assert manifest["status"] == "passed"


def test_failed_refresh_preserves_previous_snapshot(raw, config, tmp_path):
    first, _ = run_pipeline(config, tmp_path, raw=raw, source="synthetic_test", now="2021-01-01")
    bad = raw.copy()
    bad.loc[0, "volume"] = -1
    second, manifest = run_pipeline(
        config, tmp_path, raw=bad, source="synthetic_test", now="2021-01-01"
    )
    latest, _ = read_latest(tmp_path / "data")
    assert latest == first
    assert manifest["status"] == "failed"
    assert not (second / "features.parquet").exists()
    assert (second / "issues.csv").exists()


def test_hash_detects_snapshot_tampering(raw, config, tmp_path):
    path, _ = run_pipeline(config, tmp_path, raw=raw, source="synthetic_test", now="2021-01-01")
    with (path / "features.parquet").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="hash mismatch"):
        read_latest(tmp_path / "data")


def test_full_history_revision_detected(raw):
    revised = raw.copy()
    revised.loc[0, "adjusted_close"] *= 0.99
    result = revisions_against(raw, revised)
    assert result["changed_values_by_field"]["adjusted_close"] == 1
    assert result["changed_values_by_field"]["provider_close"] == 0


def test_missing_download_blocks_publication(raw, config, tmp_path, monkeypatch):
    import market_data.pipeline as pipeline

    monkeypatch.setattr(
        pipeline,
        "download_universe",
        lambda cfg, end: (raw.loc[raw.ticker.eq("AAA")], {"SPY": "test timeout"}),
    )
    _, manifest = run_pipeline(config, tmp_path, now="2021-01-01")
    assert manifest["status"] == "failed"
    assert not (tmp_path / "data" / "latest.json").exists()


def test_schema_failure_after_success_preserves_pointer(raw, config, tmp_path):
    first, _ = run_pipeline(config, tmp_path, raw=raw, source="synthetic_test", now="2021-01-01")
    _, manifest = run_pipeline(
        config, tmp_path, raw=raw.drop(columns="open"), source="synthetic_test", now="2021-01-01"
    )
    assert manifest["status"] == "failed"
    assert read_latest(tmp_path / "data")[0] == first


def test_replay_does_not_invent_retrieval_time(raw, config, tmp_path):
    _, manifest = run_pipeline(config, tmp_path, raw=raw, source="offline_input", now="2021-01-01")
    assert manifest["retrieved_at_utc"] is None
    _, replay = run_pipeline(
        config,
        tmp_path,
        raw=raw,
        source="offline_input",
        source_details={"retrieved_at_utc": "2020-04-02T00:00:00Z"},
        now="2021-01-01",
    )
    assert replay["retrieved_at_utc"] == "2020-04-02T00:00:00Z"
