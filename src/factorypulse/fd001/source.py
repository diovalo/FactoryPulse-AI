import hashlib
import io
import time
import urllib.request
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

URL = "https://data.nasa.gov/docs/legacy/CMAPSSData.zip"
SHA = "74bef434a34db25c7bf72e668ea4cd52afe5f2cf8e44367c55a82bfd91a5a34f"
ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "data/raw/CMAPSSData.zip"
SENSORS = [f"s{i:02}" for i in range(1, 22)]
COLUMNS = ["engine", "cycle", "setting1", "setting2", "setting3", *SENSORS]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def acquire(path=ARCHIVE):
    if path.exists():
        data = path.read_bytes()
    else:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(URL, timeout=90) as response:
                    data = response.read(13_000_000)
                if digest(data) == SHA:
                    break
            except OSError:
                if attempt == 3:
                    raise
            time.sleep(2**attempt)
    if digest(data) != SHA:
        raise ValueError(
            "Unexpected archive SHA-256. Verify NASA source before replacing cached data."
        )
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(path)
    return data


def validate(df, rows):
    if list(df.columns) != COLUMNS or len(df) != rows or not np.isfinite(df.to_numpy()).all():
        raise ValueError("Incorrect schema, row count or non-finite data")
    if df.duplicated(["engine", "cycle"]).any():
        raise ValueError("Duplicate engine-cycle")
    if not df.engine.is_monotonic_increasing or not np.array_equal(
        df.engine.unique(), np.arange(1, 101)
    ):
        raise ValueError("Invalid engine IDs or order")
    if not np.array_equal(df.cycle, df.groupby("engine").cumcount() + 1):
        raise ValueError("Invalid cycle order or gap")


def load(path=ARCHIVE):
    with ZipFile(io.BytesIO(acquire(path))) as z:
        if z.testzip() is not None:
            raise ValueError("ZIP CRC failure")
        parts = {k: z.read(f"{k}_FD001.txt") for k in ("train", "test", "RUL")}
    frames = []
    for key, rows in [("train", 20631), ("test", 13096)]:
        df = pd.DataFrame(np.loadtxt(io.BytesIO(parts[key])), columns=COLUMNS)
        validate(df, rows)
        frames.append(df.astype({"engine": "int64", "cycle": "int64"}))
    y = np.loadtxt(io.BytesIO(parts["RUL"]), ndmin=2)
    if y.shape != (100, 1) or not np.isfinite(y).all() or (y < 0).any() or (y % 1 != 0).any():
        raise ValueError("Invalid official labels")
    return (
        *frames,
        pd.Series(y[:, 0].astype(int), index=range(1, 101)),
        {k: digest(v) for k, v in parts.items()},
    )
