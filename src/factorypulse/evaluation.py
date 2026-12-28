"""Evaluate the frozen Phase 3 candidates without changing their predictions."""

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from threadpoolctl import threadpool_limits

from factorypulse import training as t
from factorypulse.fd001 import features as f
from factorypulse.fd001.source import ROOT, digest, load

REPORT = ROOT / "reports/fd001"
LOCAL = ROOT / "artifacts/evaluation"
FILES = ["naive.joblib", "linear.joblib", "forest.joblib", "xgboost.ubj", "lstm.pt"]


def metrics(y, p):
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    if y.ndim != 1 or y.shape != p.shape or not len(y) or not np.isfinite([y, p]).all():
        raise ValueError("Invalid prediction pairs")
    d = p - y
    penalties = np.expm1(np.where(d < 0, -d / 13, d / 10))
    mse = np.mean(d * d)
    variance = np.var(y)
    r2 = 1 - mse / variance if variance else np.nan
    # Independent reference calculations for every aggregate and engine.
    ref = math.fsum(math.expm1(abs(v) / (13 if v < 0 else 10)) for v in d)
    np.testing.assert_allclose(
        [np.sqrt(mse), np.abs(d).mean(), r2, penalties.sum(), d.mean()],
        [
            root_mean_squared_error(y, p),
            mean_absolute_error(y, p),
            r2_score(y, p) if variance else np.nan,
            ref,
            math.fsum(d) / len(d),
        ],
        rtol=1e-10,
        atol=1e-10,
    )
    counts = [int((d < 0).sum()), int((d > 0).sum()), int((d == 0).sum())]
    if sum(counts) != len(y):
        raise ValueError("Incomplete direction counts")
    return {
        "n": len(y),
        "rmse": np.sqrt(mse),
        "mae": np.abs(d).mean(),
        "r2": r2,
        "nasa": penalties.sum(),
        "nasa_mean": penalties.mean(),
        "bias": d.mean(),
        "early": counts[0],
        "late": counts[1],
        "exact": counts[2],
        "early_cost": penalties[d < 0].sum(),
        "late_cost": penalties[d > 0].sum(),
    }


def batches():
    manifest = json.loads((t.OUT / "manifest.json").read_text())
    for name, h in manifest["outputs"].items():
        if digest((t.OUT / name).read_bytes()) != h:
            raise ValueError(f"Modified artifact {name}")
    _, val, state, hashes = t.inputs()
    if hashes != manifest["inputs"] or state != json.loads((t.OUT / "scaler.json").read_text()):
        raise ValueError("Training snapshot mismatch")
    raw, test, labels, _ = load()
    for split, df in zip(("train", "validation"), f.split(raw), strict=True):
        pd.testing.assert_frame_equal(df, pd.read_parquet(t.DATA / f"{split}_cycles.parquet"))
    scaled = f.transform(test, state)
    seq, ends = f.windows(test, scaled, state["sensors"], final=True)
    index = test.groupby("engine").tail(1)[["engine", "cycle"]].reset_index(drop=True)
    index["rul"] = index.engine.map(labels)
    pd.testing.assert_frame_equal(index, pd.read_csv(t.DATA / "test_index.csv"))
    np.testing.assert_array_equal(index.engine, np.arange(1, 101))
    np.testing.assert_array_equal(test.index[ends], test.groupby("engine").tail(1).index)
    x = scaled.iloc[ends].to_numpy()
    np.testing.assert_array_equal(seq, np.load(t.DATA / "test_sequences.npy"))
    np.testing.assert_array_equal(x, np.load(t.DATA / "test_tabular.npy"))
    return val, t.Batch(x, seq, index.rul.to_numpy(), index), manifest


def benchmark(model, batch):
    one = t.Batch(batch.x[:1], batch.seq[:1], batch.y[:1], batch.index.iloc[:1])
    times = []
    for i in range(110):
        start = time.perf_counter_ns()
        t.predict(model, one)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if i >= 10:
            times.append(elapsed)
    return times


def bootstrap(detail):
    errors = detail.query("split=='official'").pivot(
        index="engine", columns="model", values="error"
    )
    draws = np.random.default_rng(42).integers(100, size=(10000, 100))
    samples = {
        name: np.sqrt((col.to_numpy()[draws] ** 2).mean(axis=1)) for name, col in errors.items()
    }
    samples["xgboost_minus_forest"] = samples["xgboost"] - samples["forest"]
    return pd.DataFrame(samples).quantile([0.025, 0.975])


def run():
    val, test, meta = batches()
    saved = pd.read_csv(t.OUT / "validation.csv", float_precision="round_trip")
    pd.testing.assert_frame_equal(val.index, saved[val.index.columns])
    REPORT.mkdir(exist_ok=True, parents=True)
    LOCAL.mkdir(exist_ok=True, parents=True)
    summary, engines, perf, rows = [], [], [], []
    torch.set_num_threads(4)
    with threadpool_limits(limits=4):
        for file in FILES:
            name = Path(file).stem
            model = t.restore(t.OUT / file)
            vp = t.predict(model, val).astype(float)
            np.testing.assert_array_equal(vp, saved[name])
            tp = t.predict(model, test).astype(float)
            times = benchmark(model, val)
            np.save(LOCAL / f"{name}_ms.npy", times)
            perf.append(
                {
                    "model": name,
                    "fit_s": meta["models"][name]["seconds"],
                    "median_ms": np.median(times),
                    "p95_ms": np.percentile(times, 95),
                }
            )
            for split, batch, p in [("validation", val, vp), ("official", test, tp)]:
                y = batch.index.rul.to_numpy()
                row = batch.index[["engine", "cycle", "rul"]].assign(
                    model=name, split=split, prediction=p, error=p - y
                )
                rows.append(row)
                for target, truth in [("raw", y), ("capped125", y.clip(max=f.CAP))]:
                    summary.append(
                        dict(split=split, model=name, target=target, **metrics(truth, p))
                    )
                for engine, g in row.groupby("engine"):
                    engines.append(
                        dict(split=split, model=name, engine=engine, **metrics(g.rul, g.prediction))
                    )
    scores = pd.DataFrame(summary)
    detail = pd.concat(rows, ignore_index=True)
    for filename, frame in [
        (REPORT / "scores.csv", scores),
        (REPORT / "runtime.csv", pd.DataFrame(perf)),
        (LOCAL / "predictions.csv", detail),
        (LOCAL / "engines.csv", pd.DataFrame(engines)),
    ]:
        frame.to_csv(filename, index=False, float_format="%.17g")
    bootstrap(detail).to_csv(REPORT / "bootstrap.csv", index_label="quantile")
    print(scores[scores.target == "raw"].round(3).to_string(index=False))
    print(pd.DataFrame(perf))
    return detail


if __name__ == "__main__":
    from factorypulse.figures import plot

    plot(run(), REPORT)
