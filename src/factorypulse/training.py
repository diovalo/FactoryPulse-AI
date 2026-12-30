"""Fit FD001 candidates. No official evaluation inputs are accepted."""

import argparse
import json
import os
import time
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from threadpoolctl import threadpool_limits
from torch import nn
from xgboost import XGBRegressor

from factorypulse.fd001 import features as f
from factorypulse.fd001.source import ROOT, digest
from factorypulse.logging_config import configure_logging

DATA = ROOT / "data/processed/fd001-v1"
OUT = ROOT / "artifacts/fd001-v1"
PARAMS = {"hidden_size": 64, "input_size": 14, "batch": 128, "epochs": 15, "lr": 0.002}
LOG = configure_logging()


@dataclass
class Batch:
    x: np.ndarray
    seq: np.ndarray
    y: np.ndarray
    index: pd.DataFrame


def inputs(root=DATA):
    meta = json.loads((root / "manifest.json").read_text())
    hashes = {}

    def checked(name):
        p = root / name
        hashes[name] = digest(p.read_bytes())
        if hashes[name] != meta["outputs"][name]:
            raise ValueError(f"Hash mismatch: {name}")
        return p

    state = json.loads(checked("scaler.json").read_text())
    batches = []
    for split in ("train", "validation"):
        df = pd.read_parquet(checked(split + "_cycles.parquet"))
        if split == "train" and f.fit(df) != state:
            raise ValueError("Scaler must be fitted on training engines alone")
        features = f.transform(df, state)
        expected, ends = f.windows(df, features, state["sensors"])
        index = pd.read_csv(checked(split + "_index.csv"))
        keys = df[["engine", "cycle"]].copy()
        keys["rul"] = f.targets(df)
        keys["rul_capped"] = keys.rul.clip(upper=f.CAP)
        pd.testing.assert_frame_equal(index, keys.iloc[ends].reset_index(drop=True))
        x = np.load(checked(split + "_tabular.npy"))
        seq = np.load(checked(split + "_sequences.npy"))
        np.testing.assert_array_equal(x, features.iloc[ends])
        np.testing.assert_array_equal(seq, expected)
        batches.append(Batch(x, seq, index.rul_capped.to_numpy(dtype=np.float32), index))
    check_split(*(b.index.engine for b in batches))
    return *batches, state, hashes


def check_split(train, val):
    a, b = set(train), set(val)
    if a & b or len(a) != 80 or len(b) != 20 or a | b != set(range(1, 101)):
        raise ValueError("Invalid or overlapping training and validation engines")


class LSTM(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.encoder = nn.LSTM(config["input_size"], config["hidden_size"], batch_first=True)
        self.head = nn.Linear(config["hidden_size"], 1)

    def forward(self, x):
        return self.head(self.encoder(x)[0][:, -1]).squeeze(1)


def recurrent(train, device, *, seed=f.SEED):
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    model = LSTM(PARAMS).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=PARAMS["lr"])
    x = torch.from_numpy(train.seq).to(device)
    y = torch.from_numpy(train.y).to(device) / f.CAP
    history = []
    for epoch in range(PARAMS["epochs"]):
        total = torch.zeros((), device=device)
        for ids in torch.randperm(len(y), device=device).split(PARAMS["batch"]):
            optimizer.zero_grad(set_to_none=True)
            loss = nn.functional.mse_loss(model(x[ids]), y[ids])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
            optimizer.step()
            total += loss.detach() * len(ids)
        history.append(float(total / len(y)))
        LOG.info("Epoch %d normalized training MSE %.6f", epoch + 1, history[-1])
    return model.cpu().eval(), history


def restore(path):
    if path.suffix == ".pt":
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        model = LSTM(checkpoint["config"])
        model.load_state_dict(checkpoint["weights"])
        return model.eval()
    if path.suffix == ".ubj":
        model = XGBRegressor()
        model.load_model(path)
        return model
    return joblib.load(path)


def predict(model, batch):
    if isinstance(model, LSTM):
        with torch.inference_mode():
            return (
                torch.cat([model(x) for x in torch.from_numpy(batch.seq).split(128)]).numpy()
                * f.CAP
            )
    return model.predict(batch.x)


def save_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")


def fit(train, val, device, out):
    predictions = val.index.copy()
    models = {
        "naive": DummyRegressor(strategy="mean"),
        "linear": LinearRegression(),
        "forest": RandomForestRegressor(
            n_estimators=100, min_samples_leaf=4, max_features=0.7, random_state=f.SEED, n_jobs=4
        ),
        "xgboost": XGBRegressor(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.05,
            tree_method="hist",
            random_state=f.SEED,
            n_jobs=4,
            objective="reg:squarederror",
        ),
        "lstm": None,
    }
    details = {}
    for name, model in models.items():
        start = time.perf_counter()
        if name == "lstm":
            model, history = recurrent(train, device)
            details[name] = {"config": PARAMS, "train_mse_normalized": history}
        else:
            model.fit(train.x, train.y)
            details[name] = {
                "config": model.get_params()
                if name != "xgboost"
                else json.loads(model.get_booster().save_config())
            }
        details[name]["seconds"] = time.perf_counter() - start
        if name == "forest":
            model.n_jobs = 1
        path = out / (name + {"lstm": ".pt", "xgboost": ".ubj"}.get(name, ".joblib"))
        if name == "lstm":
            torch.save(
                {"config": PARAMS, "weights": model.state_dict(), "target_scale": f.CAP}, path
            )
        elif name == "xgboost":
            model.save_model(path)
        else:
            joblib.dump(model, path, compress=1)
        p = predict(model, val)
        if not np.isfinite(p).all():
            raise ValueError("Nonfinite predictions")
        np.testing.assert_array_equal(p, predict(restore(path), val))
        predictions[name] = p
        LOG.info("%s fitted and restored", name)
    return predictions, details


def run(device, dest):
    torch.set_num_threads(4)
    train, val, state, hashes = inputs()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=dest.parent) as tmp, threadpool_limits(limits=4):
        stage = Path(tmp) / "models"
        stage.mkdir()
        first, details = fit(train, val, device, stage)
        second, _ = fit(train, val, device, Path(tmp))
        pd.testing.assert_frame_equal(first, second, check_exact=True)
        first.to_csv(stage / "validation.csv", index=False, float_format="%.17g")
        save_json(stage / "scaler.json", state)
        save_json(
            stage / "manifest.json",
            {
                "device": device,
                "seed": f.SEED,
                "target_cap": f.CAP,
                "window": f.WINDOW,
                "models": details,
                "replay": "identical validation predictions across two fits and reloads",
                "inputs": hashes,
                "training_code": digest(Path(__file__).read_bytes()),
                "versions": {
                    k: version(k)
                    for k in ("torch", "scikit-learn", "numpy", "xgboost", "joblib", "pandas")
                },
                "outputs": {p.name: digest(p.read_bytes()) for p in stage.iterdir()},
            },
        )
        stage.rename(dest)
        LOG.info("Verified and saved %s", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--device", choices=["cpu", "cuda"], default="cuda" if torch.cuda.is_available() else "cpu"
    )
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    run(args.device, args.out)
