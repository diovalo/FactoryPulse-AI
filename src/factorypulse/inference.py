"""Score complete histories against a pinned version or a resolved registry alias."""

import argparse
from pathlib import Path

import pandas as pd

from factorypulse.registry import NAME, connect
from factorypulse.serving import infer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", default="champion")
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    frame = (
        pd.read_parquet(args.input) if args.input.suffix == ".parquet" else pd.read_csv(args.input)
    )
    frame = frame.astype({k: "float64" for k in frame if k.startswith("s")})
    result = infer(connect(), NAME, args.version, frame)
    if args.latest:
        result = result.groupby("engine").tail(1)
    result.to_csv(args.output, index=False, mode="x")


if __name__ == "__main__":
    main()
