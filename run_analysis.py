import argparse
import logging

from market_data.analysis import analyze
from market_data.config import load_config


def main():
    parser = argparse.ArgumentParser(description="Build tables, figures, and empirical notes.")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--output", default="reports")
    args = parser.parse_args()
    config, root = load_config(args.config)
    summary, _, _ = analyze(root / config.data_dir, root / args.output)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.info("Analyzed %s instruments; reports in %s", len(summary), root / args.output)


if __name__ == "__main__":
    main()
