"""Log historical fits, verify packaged models and promote by validation policy."""

import json
import sys
from importlib.metadata import version
from pathlib import Path

import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.models import infer_signature

from factorypulse import training as t
from factorypulse.config import Settings
from factorypulse.evaluation import FILES, metrics
from factorypulse.fd001.source import ROOT, digest
from factorypulse.serving import HistoryModel, infer

NAME = "factorypulse-fd001-rul"
EXP = "FactoryPulse-FD001"
REPORT = ROOT / "reports/mlops"
LOCAL = ROOT / "artifacts/mlops"


def connect():
    if hasattr(sys.stdout, "reconfigure") and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(errors="backslashreplace")
    uri = Settings().tracking_uri
    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    mlflow.set_experiment(EXP)
    return MlflowClient(tracking_uri=uri, registry_uri=uri)


def policy(table):
    base = table.loc["naive"]
    valid = (
        table[["rmse", "mae", "nasa"]].lt(base[["rmse", "mae", "nasa"]].astype(float)).all(axis=1)
    )
    valid &= table.verified & (table.r2 > 0)
    if not valid.any():
        raise ValueError("No qualified challenger")
    return valid, table[valid].sort_values(["rmse", "mae", "nasa"]).index[0]


def params(info):
    cfg = info["config"]
    if "learner" in cfg:
        learner = cfg["learner"]
        booster = learner["gradient_booster"]
        return {
            **booster["tree_train_param"],
            **booster["gbtree_model_param"],
            "objective": learner["objective"]["name"],
            "tree_method": booster["gbtree_train_param"]["tree_method"],
        }
    return {k: str(v) for k, v in cfg.items()}


def register(client, file, meta, identity, frame, expected, scores, raw):
    name = Path(file).stem
    fingerprint = digest((identity + file).encode())
    for item in client.search_model_versions(f"name='{NAME}'"):
        if item.tags.get("fingerprint") == fingerprint:
            return item
    info = meta["models"][name]
    with mlflow.start_run(
        run_name=name,
        tags={
            "origin": "frozen Phase 3 fit",
            "dataset": "fd001-v1",
            "fingerprint": fingerprint,
            "training_source": meta["training_code"],
        },
    ):
        mlflow.log_params(
            {
                **params(info),
                "training_seed": meta["seed"],
                "cap_cycles": meta["target_cap"],
                "window_cycles": meta["window"],
                "dataset_digest": digest(json.dumps(meta["inputs"], sort_keys=True).encode()),
            }
        )
        mlflow.log_metrics({"val_" + k: float(v) for k, v in scores.items()})
        mlflow.log_metric("fit_seconds", info["seconds"])
        for step, value in enumerate(info.get("train_mse_normalized", []), 1):
            mlflow.log_metric("normalized_training_mse", value, step=step)
        for split, df in raw.items():
            dataset = mlflow.data.from_pandas(
                df,
                name="FD001-" + split,
                digest=meta["inputs"][split + "_cycles.parquet"][:32],
                source=str(t.DATA / f"{split}_cycles.parquet"),
            )
            mlflow.log_input(dataset, context=split)
        mlflow.log_artifact(str(ROOT / "uv.lock"))
        packages = [
            "mlflow",
            "torch",
            "numpy",
            "pandas",
            "scikit-learn",
            "joblib",
            "xgboost",
            "threadpoolctl",
        ]
        model = mlflow.pyfunc.log_model(
            name="fd001-" + name,
            python_model=HistoryModel(),
            signature=infer_signature(frame, expected),
            artifacts={
                "weights": str(t.OUT / file),
                "scaler": str(t.OUT / "scaler.json"),
                "manifest": str(t.OUT / "manifest.json"),
            },
            code_paths=[str(ROOT / "src/factorypulse")],
            pip_requirements=[p + "==" + version(p).split("+")[0] for p in packages],
        )
        reg = mlflow.register_model(
            model.model_uri,
            NAME,
            tags={"fingerprint": fingerprint, "candidate": name, "dataset": "fd001-v1"},
        )
        print("Registered", name, reg.version, flush=True)
        return reg


def publish():
    client = connect()
    meta = json.loads((t.OUT / "manifest.json").read_text())
    for file, h in meta["outputs"].items():
        if digest((t.OUT / file).read_bytes()) != h:
            raise ValueError("Changed training product")
    _, val, state, hashes = t.inputs()
    if meta["inputs"] != hashes or state != json.loads((t.OUT / "scaler.json").read_text()):
        raise ValueError("Data snapshot mismatch")
    saved = pd.read_csv(t.OUT / "validation.csv", float_precision="round_trip")
    pd.testing.assert_frame_equal(saved[val.index.columns], val.index)
    raw = {s: pd.read_parquet(t.DATA / f"{s}_cycles.parquet") for s in ("train", "validation")}
    frame = raw["validation"][["engine", "cycle", *state["sensors"]]]
    identity = digest(
        (t.OUT / "manifest.json").read_bytes()
        + (ROOT / "uv.lock").read_bytes()
        + b"".join(
            (ROOT / "src/factorypulse" / p).read_text().encode()
            for p in ("serving.py", "training.py", "fd001/features.py")
        )
    )
    rows = {}
    for file in FILES:
        name = Path(file).stem
        expected = saved[["engine", "cycle"]].assign(prediction=saved[name].astype(float))
        scores = metrics(saved.rul, saved[name])
        reg = register(client, file, meta, identity, frame, expected, scores, raw)
        tracked = client.get_run(reg.run_id)
        if (
            tracked.info.status != "FINISHED"
            or tracked.data.metrics.get("val_rmse") != scores["rmse"]
        ):
            raise ValueError(f"Unverified tracking record for {name}")
        result = infer(client, NAME, reg.version, frame)
        pd.testing.assert_frame_equal(result[expected.columns], expected, check_exact=True)
        client.set_model_version_tag(NAME, reg.version, "parity", "verified")
        rows[name] = {"version": int(reg.version), "run_id": reg.run_id, "verified": True, **scores}
    table = pd.DataFrame.from_dict(rows, orient="index")
    table.index.name = "model"
    table["eligible"], winner = policy(table)
    table["selected"] = table.index == winner
    selected = str(table.loc[winner, "version"])
    REPORT.mkdir(exist_ok=True, parents=True)
    table.to_csv(REPORT / "comparison.csv")
    with mlflow.start_run(run_name="validation-comparison"):
        mlflow.log_artifact(str(REPORT / "comparison.csv"))
        mlflow.log_params(
            {
                "winner": winner,
                "version": selected,
                "policy": "v1: parity, positive R2, beat mean on RMSE MAE NASA, rank RMSE MAE NASA",
            }
        )
        aliases = client.get_registered_model(NAME).aliases
        previous = aliases.get("champion")
        if previous and str(previous) != selected:
            old = client.get_run(client.get_model_version(NAME, previous).run_id)
            if (
                old.data.params["dataset_digest"]
                != client.get_run(table.loc[winner, "run_id"]).data.params["dataset_digest"]
                or old.data.metrics["val_rmse"] <= table.loc[winner, "rmse"]
            ):
                raise ValueError("Incumbent retained: incompatible data or no RMSE improvement")
            client.set_registered_model_alias(NAME, "previous", previous)
        client.set_registered_model_alias(NAME, "champion", selected)
        print("Champion", winner, selected)


if __name__ == "__main__":
    publish()
