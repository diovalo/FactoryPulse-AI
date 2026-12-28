import json

import numpy as np
import pandas as pd
import pytest
import shap

from factorypulse import training as t
from factorypulse.explain import LOCAL, REPORT, group, verify
from factorypulse.fd001.source import digest


def test_signed_grouping():
    cols = ["s01", "s01_slope", "s01_delta", "s01_mean", "s01_std"]
    a = np.array([[4.0, -4.0, 0.0, 0.0, 0.0]])
    np.testing.assert_array_equal(group(a, cols, ["s01"]), [[0.0]])
    with pytest.raises(ValueError):
        group(a, cols[:-1], ["s01"])


def test_invalid_explanations():
    for value in (np.nan, 1.0):
        with pytest.raises(ValueError):
            verify(0, np.array([[value]]), np.zeros(1))


@pytest.mark.parametrize(
    ("name", "filename"), [("xgboost", "xgboost.ubj"), ("forest", "forest.joblib")]
)
def test_explanation_snapshot(name, filename):
    path = LOCAL / f"{name}.npz"
    if not path.exists():
        pytest.skip("Generate Phase 6 SHAP arrays first")
    d = dict(np.load(path))
    meta = json.loads((REPORT / "audit.json").read_text())[name]
    assert digest(path.read_bytes()) == meta["sha256"]
    val = pd.read_csv(t.OUT / "validation.csv", float_precision="round_trip")
    for key in ["engine", "cycle", "rul"]:
        np.testing.assert_array_equal(d[key], val[key])
    np.testing.assert_array_equal(d["pred"], val[name])
    assert d["values"].shape == (3272, 70)
    np.testing.assert_allclose(d["values"].reshape(-1, 5, 14).sum(axis=1), d["grouped"], atol=1e-10)
    np.testing.assert_allclose(d["base"] + d["grouped"].sum(axis=1), val[name], rtol=0, atol=0.001)
    for key, labels, file in [("values", "columns", "features"), ("grouped", "sensors", "sensors")]:
        table = pd.read_csv(REPORT / f"{file}.csv", index_col=0)
        np.testing.assert_allclose(table.loc[d[labels], name], np.abs(d[key]).mean(axis=0))
    indices = val.groupby("engine").tail(1).index
    x = np.load(t.DATA / "validation_tabular.npy")[indices]
    explainer = shap.TreeExplainer(
        t.restore(t.OUT / filename), feature_perturbation="tree_path_dependent"
    )
    np.testing.assert_allclose(explainer.shap_values(x), d["values"][indices], rtol=0, atol=1e-6)
    trend = pd.read_csv(REPORT / "trends.csv")
    trend = trend[trend.model == name]
    assert len(trend) == 101
    np.testing.assert_allclose(
        trend[d["sensors"]].sum(axis=1) + d["base"], trend.prediction, rtol=0, atol=0.001
    )
    local = pd.read_csv(REPORT / "individual.csv", index_col=0)
    idx = val.index[(val.engine == val.engine.min()) & (val.rul == 30)].item()
    np.testing.assert_allclose(local.loc[d["sensors"], name], d["grouped"][idx])
    detail = pd.read_csv(REPORT / "individual_features.csv", index_col=0)
    np.testing.assert_allclose(detail.loc[d["columns"], name], d["values"][idx], atol=1e-10)
    summary = json.loads((REPORT / "individual.json").read_text())[name]
    assert summary["prediction"] == val[name][idx]
    assert summary["cycle"] == val.cycle[idx]
    engine_means = pd.read_csv(REPORT / "engine_importance.csv", index_col="engine")
    engine_means = engine_means[engine_means.model == name]
    assert len(engine_means) == 20
    for engine, row in engine_means.iterrows():
        np.testing.assert_allclose(
            row[d["sensors"]].to_numpy(dtype=float),
            np.abs(d["grouped"][d["engine"] == engine]).mean(axis=0),
        )
    for rul in range(101):
        ids = d["rul"] == rul
        assert len(np.unique(d["engine"][ids])) == 20
        np.testing.assert_allclose(
            trend[trend.rul == rul][d["sensors"]].to_numpy()[0],
            d["grouped"][ids].mean(axis=0),
            atol=1e-10,
        )
