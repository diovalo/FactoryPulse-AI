"""Batch monitoring of observed readings, predictions and optional delayed labels."""

import argparse
import json
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset
from scipy.stats import wasserstein_distance

from factorypulse import training as t
from factorypulse.evaluation import metrics
from factorypulse.fd001.features import targets
from factorypulse.registry import LOCAL, NAME, REPORT, connect
from factorypulse.serving import resolve

LIMIT = 0.2
KEYS = ["engine", "cycle"]


def distances(ref, cur):
    result = {}
    for col in ref:
        a, b = ref[col], cur[col]
        scale = a.std(ddof=0)
        if scale <= 0 or not np.isfinite(a).all() or not np.isfinite(b).all():
            raise ValueError(f"Invalid distribution for {col}")
        result[col] = float(wasserstein_distance(a, b) / scale)
    return result


def performance(pred, labels):
    if labels is None:
        return {"labeled": 0}
    paired = pred.merge(labels[KEYS + ["rul"]], on=KEYS, validate="one_to_one").dropna(
        subset=["rul"]
    )
    if (paired.rul < 0).any():
        raise ValueError("Negative remaining life")
    if paired.empty:
        return {"labeled": 0}
    stats = metrics(paired.rul, paired.prediction)
    return {
        "labeled": len(paired),
        **{"observed_" + k: v for k, v in stats.items() if np.isfinite(v)},
    }


def observe(model, frame, sensors):
    x = frame[KEYS + sensors].copy()
    x[sensors] = x[sensors].astype(float)
    pred = model.predict(x)
    return pred.merge(x, on=KEYS, validate="one_to_one")


def monitor(selector="champion", current=None, labels=None):
    client = connect()
    reg = resolve(client, NAME, selector)
    model = mlflow.pyfunc.load_model(f"models:/{NAME}/{reg.version}")
    sensors = model.unwrap_python_model().state["sensors"]
    manifest = json.loads((t.OUT / "manifest.json").read_text())
    inputs = manifest["inputs"]
    if client.get_run(reg.run_id).data.params["dataset_digest"] != t.digest(
        json.dumps(inputs, sort_keys=True).encode()
    ):
        raise ValueError("Reference data does not match registered version")

    def cycles(split):
        path = t.DATA / f"{split}_cycles.parquet"
        if t.digest(path.read_bytes()) != inputs[path.name]:
            raise ValueError("Changed reference data")
        return pd.read_parquet(path)

    train = cycles("train")
    ref = observe(model, train, sensors)
    cols = sensors + ["prediction"]
    if current is None:
        val = cycles("validation")
        labels = val[KEYS].assign(rul=targets(val))
        shift = val.copy()
        for col, direction in {"s04": 1, "s11": 1, "s12": -1, "s20": -1}.items():
            shift[col] += direction * 2 * train[col].std(ddof=0)
        scenarios = {"validation": val, "simulated_sensor_bias": shift}
    else:
        scenarios = {"observed": current}
    summaries = []
    for scenario, frame in scenarios.items():
        obs = observe(model, frame, sensors)
        dist = distances(ref[cols], obs[cols])
        alerts = [c for c in sensors if dist[c] >= LIMIT]
        stats = {
            "rows": len(obs),
            "sensor_alerts": len(alerts),
            "prediction_alert": int(dist["prediction"] >= LIMIT),
            "prediction_mean": obs.prediction.mean(),
            "prediction_std": obs.prediction.std(ddof=0),
            **performance(obs, labels),
        }
        with mlflow.start_run(
            run_name="monitor-" + scenario,
            tags={"scenario": scenario, "registry": NAME, "model_version": str(reg.version)},
        ) as run:
            folder = LOCAL / run.info.run_id
            folder.mkdir(parents=True, exist_ok=True)
            html = folder / "drift.html"
            Report([DataDriftPreset(method="wasserstein", threshold=LIMIT)]).run(
                reference_data=ref[cols], current_data=obs[cols]
            ).save_html(str(html))
            mlflow.log_artifact(str(html))
            mlflow.log_dict({"distances": dist, "flagged_sensors": alerts}, "drift.json")
            mlflow.log_params(
                {"threshold": LIMIT, "reference": "train endpoints", "source_run": reg.run_id}
            )
            mlflow.log_metrics({**stats, **{"distance_" + k: v for k, v in dist.items()}})
            summary = {
                "scenario": scenario,
                "version": reg.version,
                "run_id": run.info.run_id,
                "flagged_sensors": alerts,
                "distances": dist,
                **stats,
            }
            t.save_json(folder / "summary.json", summary)
            mlflow.log_artifact(str(folder / "summary.json"))
            summaries.append(summary)
            print(json.dumps(stats))
    if current is None:
        REPORT.mkdir(exist_ok=True, parents=True)
        t.save_json(REPORT / "monitoring.json", summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="champion")
    parser.add_argument("--current", type=Path)
    parser.add_argument("--labels", type=Path)
    args = parser.parse_args()
    if args.labels and not args.current:
        parser.error("--labels requires --current")
    monitor(
        args.version,
        pd.read_csv(args.current) if args.current else None,
        pd.read_csv(args.labels) if args.labels else None,
    )
