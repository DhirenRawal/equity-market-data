import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd


def _json_default(value):
    if isinstance(value, (pd.Timestamp, Path)):
        return str(value)
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, default=_json_default, allow_nan=False) + "\n")
    os.replace(temporary, path)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_latest(data_dir):
    root = Path(data_dir)
    pointer = json.loads((root / "latest.json").read_text())
    path = root / "runs" / pointer["run_id"]
    manifest = json.loads((path / "manifest.json").read_text())
    if manifest["status"] != "passed":
        raise ValueError("latest pointer references an unsuccessful run")
    for name, expected in manifest["artifacts"].items():
        if sha256(path / name) != expected:
            raise ValueError(f"snapshot hash mismatch: {name}")
    return path, manifest
