"""MLflow model interface for complete per-engine histories."""

import json
from pathlib import Path

import mlflow
import numpy as np
import torch
from threadpoolctl import threadpool_limits

from factorypulse import training as t
from factorypulse.fd001 import features as f
from factorypulse.fd001.source import digest


def prepare(frame, state):
    columns = ["engine", "cycle", *state["sensors"]]
    if not set(columns) <= set(frame.columns) or frame.empty or frame.columns.duplicated().any():
        raise ValueError("Missing or duplicate input columns")
    df = frame[columns].reset_index(drop=True)
    if (
        not np.isfinite(df.to_numpy(dtype=float)).all()
        or (df.engine <= 0).any()
        or (df.engine % 1 != 0).any()
    ):
        raise ValueError("Invalid engine or reading")
    groups = df.groupby("engine", sort=False)
    if (groups.size() < f.WINDOW).any() or not (df.cycle == groups.cumcount() + 1).all():
        raise ValueError("Supply consecutive cycles from one, at least 30 per engine")
    scaled = f.transform(df, state)
    seq, ends = f.windows(df, scaled, state["sensors"])
    keys = df.iloc[ends][["engine", "cycle"]].reset_index(drop=True)
    return t.Batch(scaled.iloc[ends].to_numpy(), seq, np.empty(0), keys)


class HistoryModel(mlflow.pyfunc.PythonModel):
    def load_context(self, context):
        paths = context.artifacts
        meta = json.loads(Path(paths["manifest"]).read_text())
        for key in ("weights", "scaler"):
            path = Path(paths[key])
            if digest(path.read_bytes()) != meta["outputs"][path.name]:
                raise ValueError("Changed model artifact")
        self.state = json.loads(Path(paths["scaler"]).read_text())
        self.model = t.restore(Path(paths["weights"]))

    def predict(self, context, model_input):
        batch = prepare(model_input, self.state)
        torch.set_num_threads(4)
        with threadpool_limits(limits=4):
            pred = t.predict(self.model, batch)
        if not np.isfinite(pred).all():
            raise ValueError("Invalid predictions")
        return batch.index.assign(prediction=pred.astype(float))


def resolve(client, name, selector):
    if str(selector).isdigit():
        return client.get_model_version(name, str(selector))
    return client.get_model_version_by_alias(name, selector)


def infer(client, name, selector, frame):
    version = resolve(client, name, selector)
    model = mlflow.pyfunc.load_model(f"models:/{name}/{version.version}")
    return model.predict(frame).assign(version=str(version.version))
