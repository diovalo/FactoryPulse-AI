import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import features as f
from .report import report
from .source import ROOT, SHA, URL, digest, load


def write(path, obj):
    path.write_bytes((json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def build(out):
    raw, test, labels, hashes = load()
    train, val = f.split(raw)
    state = f.fit(train)
    write(out / "scaler.json", state)
    report(train, out)
    summary = {}
    for name, df in (("train", train), ("validation", val), ("test", test)):
        official = name == "test"
        x = f.transform(df, state)
        seq, ends = f.windows(df, x, state["sensors"], final=official)
        keys = df[["engine", "cycle"]].iloc[ends].reset_index(drop=True)
        if official:
            keys["rul"] = keys.engine.map(labels)
        else:
            keys["rul"] = f.targets(df).iloc[ends].to_numpy()
            keys["rul_capped"] = keys.rul.clip(upper=f.CAP)
        # Aligned row positions across metadata, tabular matrix and sequences.
        keys.to_csv(out / f"{name}_index.csv", index=False)
        np.save(out / f"{name}_tabular.npy", x.iloc[ends].to_numpy())
        np.save(out / f"{name}_sequences.npy", seq)
        df.to_parquet(out / f"{name}_cycles.parquet", index=False)
        lengths = df.groupby("engine").size()
        summary[name] = {
            "ids": lengths.index.tolist(),
            "rows": len(df),
            "examples": len(keys),
            "min_cycles": int(lengths.min()),
            "max_cycles": int(lengths.max()),
            "missing": int(df.isna().sum().sum()),
            "duplicates": int(df.duplicated().sum()),
            "rul_range": [int(keys.rul.min()), int(keys.rul.max())],
        }
    meta = {
        "version": "fd001-v1",
        "url": URL,
        "archive_sha256": SHA,
        "members": hashes,
        "seed": f.SEED,
        "window": f.WINDOW,
        "rolling": f.ROLL,
        "cap": f.CAP,
        "dominant": f.DOMINANT,
        "splits": summary,
        "lock_sha256": digest((ROOT / "uv.lock").read_bytes()),
        "code": {
            p.name: digest(p.read_text(encoding="utf8").encode())
            for p in Path(__file__).parent.glob("*.py")
        },
        "outputs": {p.name: digest(p.read_bytes()) for p in out.iterdir()},
    }
    write(out / "manifest.json", meta)
    return meta


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare every output")
    args = parser.parse_args()
    dest = ROOT / "data/processed/fd001-v1"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "build"
        stage.mkdir()
        meta = build(stage)
        if dest.exists() or args.verify:
            for p in stage.iterdir():
                if not (dest / p.name).exists() or p.read_bytes() != (dest / p.name).read_bytes():
                    raise ValueError(
                        f"Mismatch in {p.name}. Preserve existing version and review changes."
                    )
            print("Byte-for-byte rebuild verified")
        else:
            stage.rename(dest)
        print(dest)
        for k, v in meta["splits"].items():
            print(k, {a: b for a, b in v.items() if a != "ids"})


if __name__ == "__main__":
    main()
