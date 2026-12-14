import argparse
import logging

import pandas as pd

from market_data.config import load_config
from market_data.pipeline import run_pipeline
from market_data.storage import sha256


def main():
    parser = argparse.ArgumentParser(
        description="Download and validate a full daily equity snapshot."
    )
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--input", help="Offline normalized Parquet input; no network requests")
    parser.add_argument("--source", default="offline_input", help="Provenance label for --input")
    parser.add_argument(
        "--analyze", action="store_true", help="Also write research tables, figures, and notes"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    config, root = load_config(args.config)
    raw = pd.read_parquet(args.input) if args.input else None
    details = {"input_sha256": sha256(args.input)} if args.input else None
    path, manifest = run_pipeline(
        config,
        root,
        raw=raw,
        source=args.source if args.input else "yahoo_finance",
        source_details=details,
    )
    logging.info("Run details: %s", path)
    if args.analyze and manifest["status"] == "passed":
        from market_data.analysis import analyze

        analyze(root / config.data_dir, root / "reports")
    return 0 if manifest["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
