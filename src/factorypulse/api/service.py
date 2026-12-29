"""Pinned registry access and causal inference."""

import json
from functools import lru_cache
from threading import RLock

import mlflow
import pandas as pd
from fastapi import HTTPException

from factorypulse.api.store import ART, DATA, KEYS, rows
from factorypulse.config import Settings
from factorypulse.contracts import SENSORS, validate_model
from factorypulse.fd001.source import digest
from factorypulse.registry import NAME

uri = Settings().tracking_uri
mlflow.set_tracking_uri(uri)
mlflow.set_registry_uri(uri)
client = mlflow.MlflowClient(tracking_uri=uri, registry_uri=uri)
lock = RLock()


def resolve(version=None):
    if version is None:
        version = int(client.get_model_version_by_alias(NAME, "champion").version)
    matches = rows("SELECT version,model,run_id FROM candidates WHERE version=:v", v=version)
    if not matches:
        raise HTTPException(404, "Unknown snapshot version")
    reg = client.get_model_version(NAME, str(version))
    if (
        reg.run_id != matches[0]["run_id"]
        or reg.tags.get("parity") != "verified"
        or reg.status != "READY"
    ):
        raise HTTPException(503, "Registry and replay snapshot disagree")
    return version


@lru_cache(maxsize=5)
def model(version):
    wrapper = mlflow.pyfunc.load_model(f"models:/{NAME}/{version}")
    try:
        validate_model(wrapper)
    except ValueError as exc:
        raise HTTPException(503, "Incompatible registered model schema") from exc
    return wrapper


def histories(ids, cycle):
    data = rows(
        """SELECT engine,cycle,readings FROM observations
        WHERE engine=ANY(:ids) AND cycle<=:end ORDER BY engine,cycle""",
        ids=ids,
        end=cycle,
    )
    frame = pd.DataFrame(
        [{"engine": d["engine"], "cycle": d["cycle"], **d["readings"]} for d in data]
    )
    if (
        frame.empty
        or set(frame.engine) != set(ids)
        or (frame.groupby("engine").size() != cycle).any()
    ):
        raise HTTPException(404, "Engine or cycle unavailable")
    return frame


def predict(frame, version):
    with lock:
        result = model(version).predict(frame[KEYS + SENSORS])
    return result.assign(version=version)


@lru_cache(maxsize=3)
def reference(version):
    path = DATA / "train_cycles.parquet"
    meta = json.loads((ART / "fd001-v1/manifest.json").read_text())
    if digest(path.read_bytes()) != meta["inputs"][path.name]:
        raise HTTPException(503, "Invalid training reference")
    frame = pd.read_parquet(path)
    return predict(frame, version).merge(frame, on=KEYS, validate="one_to_one")


def drift(frame, version):
    from factorypulse.monitoring import LIMIT, distances

    current = predict(frame, version).merge(frame, on=KEYS, validate="one_to_one")
    if len(current) < 30:
        raise HTTPException(422, "At least 30 eligible windows required")
    with lock:
        ref = reference(version)
    columns = SENSORS + ["prediction"]
    if ref.prediction.nunique() == 1:
        columns = SENSORS
    scores = distances(ref[columns], current[columns])
    return {
        "version": version,
        "rows": len(current),
        "threshold": LIMIT,
        "distances": scores,
        "flagged_sensors": [s for s in SENSORS if scores[s] >= LIMIT],
        "prediction_alert": scores["prediction"] >= LIMIT if "prediction" in scores else None,
    }


def explain(frame, version):
    from factorypulse.explain import group, np, shap, verify
    from factorypulse.serving import prepare

    candidate = rows("SELECT model FROM candidates WHERE version=:v", v=version)[0]
    if candidate["model"] not in ("xgboost", "forest"):
        raise HTTPException(409, "SHAP unavailable for this model")
    with lock:
        impl = model(version).unwrap_python_model()
        state = impl.state
        batch = prepare(frame, state)
        x = batch.x[-1:]
        pred = impl.model.predict(x)
        tree = shap.TreeExplainer(impl.model, feature_perturbation="tree_path_dependent")
        values = np.asarray(tree.shap_values(x), dtype=float)
        base = float(np.asarray(tree.expected_value).item())
        sensors = group(values, state["columns"], state["sensors"])
        verify(base, values, pred)
        verify(base, sensors, pred)
    return {
        "version": version,
        "engine": int(frame.engine.iloc[-1]),
        "cycle": len(frame),
        "prediction": float(pred[0]),
        "explanation": {
            "base": base,
            "features": dict(zip(state["columns"], values[0].tolist(), strict=True)),
            "sensors": dict(zip(state["sensors"], sensors[0].tolist(), strict=True)),
        },
    }
