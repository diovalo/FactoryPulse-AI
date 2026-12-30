"""Fixed-split FD001 LSTM sensitivity study, separate from the registry."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from factorypulse import evaluation as ev
from factorypulse import training as t
from factorypulse.fd001.source import ROOT, digest

SEEDS = (42, 43, 44, 45, 46)
METRICS = ["rmse", "mae", "r2", "nasa", "bias"]
LOCAL = ROOT / "artifacts/lstm-seeds"


def summarize(scores):
    records = []
    for split, n in [("validation", 3272), ("official", 100)]:
        for target in ("raw", "capped125"):
            group = scores[(scores.split == split) & (scores.target == target)]
            if sorted(group.seed) != list(SEEDS) or not group.n.eq(n).all():
                raise ValueError("Incomplete seed study")
            for metric in METRICS:
                v = group[metric].to_numpy(dtype=float)
                if not np.isfinite(v).all():
                    raise ValueError("Nonfinite seed metric")
                records.append(
                    {
                        "split": split,
                        "target": target,
                        "metric": metric,
                        "mean": v.mean(),
                        "std": v.std(ddof=1),
                        "minimum": v.min(),
                        "maximum": v.max(),
                    }
                )
    return pd.DataFrame(records)


def run(device, dest):
    if dest.exists():
        raise FileExistsError(dest)
    torch.set_num_threads(4)
    train, val, _, hashes = t.inputs()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp, threadpool_limits(limits=4):
        stage = Path(tmp) / "study"
        stage.mkdir()
        histories = {}
        for seed in SEEDS:
            t.LOG.info("Training seed %d", seed)
            model, histories[seed] = t.recurrent(train, device, seed=seed)
            path = stage / f"{seed}.pt"
            torch.save(
                {"config": t.PARAMS, "weights": model.state_dict(), "target_scale": t.f.CAP}, path
            )
            np.testing.assert_array_equal(t.predict(model, val), t.predict(t.restore(path), val))

        # Official endpoints are loaded only after all five fits have finished.
        val, test, reference = ev.batches()
        if reference["inputs"] != hashes:
            raise ValueError("Input snapshot changed")
        rows = []
        for split, batch in [("validation", val), ("official", test)]:
            predictions = batch.index.copy()
            y = batch.index.rul.to_numpy()
            for seed in SEEDS:
                p = t.predict(t.restore(stage / f"{seed}.pt"), batch).astype(float)
                predictions[str(seed)] = p
                for target, truth in [("raw", y), ("capped125", y.clip(max=t.f.CAP))]:
                    rows.append(dict(split=split, target=target, seed=seed, **ev.metrics(truth, p)))
            predictions.to_csv(stage / f"{split}.csv", index=False, float_format="%.17g")
        scores = pd.DataFrame(rows)
        summary = summarize(scores)
        for name, frame in [("scores", scores), ("summary", summary)]:
            frame.to_csv(
                stage / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n"
            )
        t.save_json(
            stage / "manifest.json",
            {
                "device": device,
                "torch": str(torch.__version__),
                "config": t.PARAMS,
                "split_seed": t.f.SEED,
                "inputs": hashes,
                "train_mse_normalized": histories,
                "outputs": {p.name: digest(p.read_bytes()) for p in stage.iterdir()},
            },
        )
        stage.rename(dest)
        print(summary[summary.target == "raw"].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--device", choices=["cuda", "cpu"], default="cuda" if torch.cuda.is_available() else "cpu"
    )
    parser.add_argument("--out", type=Path, default=LOCAL)
    args = parser.parse_args()
    run(args.device, args.out)
