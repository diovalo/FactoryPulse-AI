"""Tree-path-dependent SHAP for the registered FD001 validation snapshot."""

import json

import mlflow
import numpy as np
import pandas as pd
import shap

from factorypulse import training as t
from factorypulse.fd001.source import ROOT, digest
from factorypulse.registry import NAME, connect

LOCAL = ROOT / "artifacts/explain"
REPORT = ROOT / "reports/explain"
MODELS = ("xgboost", "forest")
TOL = 0.001


def group(values, columns, sensors):
    expected = {s + suffix for s in sensors for suffix in ("", "_mean", "_std", "_slope", "_delta")}
    if len(columns) != len(expected) or set(columns) != expected or values.shape[1] != len(columns):
        raise ValueError("Invalid feature schema")
    return np.column_stack(
        [values[:, [c.split("_")[0] == s for c in columns]].sum(axis=1) for s in sensors]
    )


def verify(base, values, pred):
    if not np.isfinite(values).all() or not np.isfinite(pred).all() or not np.isfinite(base):
        raise ValueError("Nonfinite explanation")
    err = np.max(np.abs(base + values.sum(axis=1) - pred))
    if err > TOL:
        raise ValueError(f"SHAP reconstruction error: {err}")
    return float(err)


def compute():
    client = connect()
    table = pd.read_csv(ROOT / "reports/mlops/comparison.csv", index_col="model")
    _, val, state, hashes = t.inputs()
    raw = pd.read_parquet(t.DATA / "validation_cycles.parquet")[
        ["engine", "cycle", *state["sensors"]]
    ]
    saved = pd.read_csv(t.OUT / "validation.csv", float_precision="round_trip")
    pd.testing.assert_frame_equal(val.index, saved[val.index.columns])
    meta = json.loads((t.OUT / "manifest.json").read_text())
    if (
        meta["inputs"] != hashes
        or digest((t.OUT / "validation.csv").read_bytes()) != meta["outputs"]["validation.csv"]
    ):
        raise ValueError("Snapshot mismatch")
    LOCAL.mkdir(exist_ok=True, parents=True)
    for name in MODELS:
        row = table.loc[name]
        reg = client.get_model_version(NAME, str(row.version))
        if (
            reg.run_id != row.run_id
            or reg.tags["candidate"] != name
            or reg.tags["parity"] != "verified"
        ):
            raise ValueError("Registry identity mismatch")
        wrapper = mlflow.pyfunc.load_model(f"models:/{NAME}/{reg.version}")
        impl = wrapper.unwrap_python_model()
        if impl.state != state:
            raise ValueError("Scaler mismatch")
        replay = wrapper.predict(raw)
        pd.testing.assert_frame_equal(replay[["engine", "cycle"]], val.index[["engine", "cycle"]])
        pred = replay.prediction.to_numpy()
        np.testing.assert_array_equal(pred, saved[name])
        print("Explaining", name, reg.version, flush=True)
        explainer = shap.TreeExplainer(impl.model, feature_perturbation="tree_path_dependent")
        values = np.asarray(explainer.shap_values(val.x, check_additivity=True), dtype=float)
        base = float(np.asarray(explainer.expected_value).item())
        grouped = group(values, state["columns"], state["sensors"])
        errors = [verify(base, a, pred) for a in (values, grouped)]
        np.savez_compressed(
            LOCAL / f"{name}.npz",
            values=values,
            grouped=grouped,
            pred=pred,
            base=base,
            columns=state["columns"],
            sensors=state["sensors"],
            engine=val.index.engine,
            cycle=val.index.cycle,
            rul=val.index.rul,
            version=str(reg.version),
            run_id=reg.run_id,
            shap_version=shap.__version__,
        )
        print(name, base, errors, flush=True)


if __name__ == "__main__":
    from factorypulse.explain_report import render

    compute()
    render()
