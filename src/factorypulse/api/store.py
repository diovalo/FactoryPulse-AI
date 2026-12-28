"""Load a verified, versioned replay snapshot atomically."""

import json

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

from factorypulse.config import Settings
from factorypulse.fd001.source import ROOT, digest

db = create_engine(
    Settings().database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    connect_args={"connect_timeout": 4},
    hide_parameters=True,
)
REPORT = ROOT / "reports"
DATA = ROOT / "data/processed/fd001-v1"
ART = ROOT / "artifacts"
KEYS = ["engine", "cycle"]


def rows(sql, **params):
    with db.connect() as con:
        return [dict(x) for x in con.execute(text(sql), params).mappings()]


def seed():
    meta = json.loads((ART / "fd001-v1/manifest.json").read_text())
    path = DATA / "validation_cycles.parquet"
    fingerprint = digest(path.read_bytes())
    saved = ART / "fd001-v1/validation.csv"
    if (
        fingerprint != meta["inputs"][path.name]
        or digest(saved.read_bytes()) != meta["outputs"][saved.name]
    ):
        raise ValueError("Invalid snapshot")
    raw = pd.read_parquet(path)
    preds = pd.read_csv(saved, float_precision="round_trip")
    pd.testing.assert_frame_equal(
        preds[KEYS], raw.loc[raw.cycle >= 30, KEYS].reset_index(drop=True)
    )
    models = pd.read_csv(REPORT / "mlops/comparison.csv")
    scores = pd.read_csv(REPORT / "fd001/scores.csv")
    times = pd.read_csv(REPORT / "fd001/runtime.csv").set_index("model")
    audit = json.loads((REPORT / "explain/audit.json").read_text())
    with db.begin() as con:
        con.execute(text("SELECT pg_advisory_xact_lock(720017)"))
        con.execute(
            text("""INSERT INTO observations VALUES (:engine,:cycle,CAST(:r AS jsonb))
            ON CONFLICT DO NOTHING"""),
            [
                {"engine": d.pop("engine"), "cycle": d.pop("cycle"), "r": json.dumps(d)}
                for d in raw.to_dict("records")
            ],
        )
        for row in models.itertuples():
            name = row.model
            metrics = {
                "timing": times.loc[name].to_dict(),
                "scores": scores[scores.model == name].to_dict("records"),
            }
            importance = None
            local = [None] * len(preds)
            if name in audit:
                a = audit[name]
                file = ART / f"explain/{name}.npz"
                if digest(file.read_bytes()) != a["sha256"] or row.run_id != a["run_id"]:
                    raise ValueError("SHAP version mismatch")
                d = dict(np.load(file))
                for key in KEYS:
                    np.testing.assert_array_equal(d[key], preds[key])
                np.testing.assert_array_equal(d["pred"], preds[name])
                np.testing.assert_allclose(
                    d["base"] + d["grouped"].sum(axis=1), preds[name], atol=0.001, rtol=0
                )
                importance = {
                    k: pd.read_csv(REPORT / f"explain/{k}.csv", index_col=0)[name].to_dict()
                    for k in ("features", "sensors")
                }
                local = [
                    json.dumps(
                        {
                            "base": float(d["base"]),
                            "sensors": dict(zip(d["sensors"], s, strict=True)),
                            "features": dict(zip(d["columns"], x, strict=True)),
                        }
                    )
                    for s, x in zip(d["grouped"], d["values"], strict=True)
                ]
            con.execute(
                text("""INSERT INTO candidates VALUES (:v,:m,:r,:h,CAST(:scores AS jsonb),CAST(:imp AS jsonb))
                ON CONFLICT DO NOTHING"""),
                {
                    "v": row.version,
                    "m": name,
                    "r": row.run_id,
                    "h": fingerprint,
                    "scores": json.dumps(metrics, allow_nan=False),
                    "imp": json.dumps(importance),
                },
            )
            if not con.scalar(
                text("SELECT 1 FROM candidates WHERE version=:v AND run_id=:r AND dataset_hash=:h"),
                {"v": row.version, "r": row.run_id, "h": fingerprint},
            ):
                raise ValueError("Registry snapshot conflict")
            con.execute(
                text(
                    """INSERT INTO estimates VALUES (:v,:e,:c,:p,CAST(:x AS jsonb)) ON CONFLICT DO NOTHING"""
                ),
                [
                    {"v": row.version, "e": int(e), "c": int(c), "p": float(p), "x": x}
                    for e, c, p, x in zip(
                        preds.engine, preds.cycle, preds[name], local, strict=True
                    )
                ],
            )
        for report in json.loads((REPORT / "mlops/monitoring.json").read_text()):
            con.execute(
                text("""INSERT INTO drift_reports(run_id,version,scenario,report) VALUES
                (:r,:v,:s,CAST(:data AS jsonb)) ON CONFLICT DO NOTHING"""),
                {
                    "r": report["run_id"],
                    "v": int(report["version"]),
                    "s": report["scenario"],
                    "data": json.dumps(report),
                },
            )
    print("Loaded", len(raw), "observations and", len(preds) * len(models), "predictions")


if __name__ == "__main__":
    seed()
