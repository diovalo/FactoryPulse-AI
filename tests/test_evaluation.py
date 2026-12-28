import json
import math

import numpy as np
import pandas as pd
import pytest

from factorypulse import evaluation as e


def test_asymmetry():
    m = e.metrics([13, 10, 20], [0, 20, 20])
    assert m["nasa"] == pytest.approx(2 * (math.e - 1))
    assert m["early"] == m["late"] == m["exact"] == 1
    assert np.isnan(e.metrics([7], [9])["r2"])
    with pytest.raises(ValueError):
        e.metrics([0], [np.inf])


def test_reconcile():
    if not (e.LOCAL / "predictions.csv").exists():
        pytest.skip("Generate Phase 4 evaluation first")
    rows = pd.read_csv(e.LOCAL / "predictions.csv", float_precision="round_trip")
    engines = pd.read_csv(e.LOCAL / "engines.csv")
    scores = pd.read_csv(e.REPORT / "scores.csv")
    assert len(scores) == 20 and len(engines) == 600
    for s in scores.itertuples():
        g = rows[(rows.model == s.model) & (rows.split == s.split)]
        y = g.rul if s.target == "raw" else g.rul.clip(upper=125)
        d = g.prediction - y
        assert len(d) == s.n == (100 if s.split == "official" else 3272)
        assert [s.early, s.late, s.exact] == [(d < 0).sum(), (d > 0).sum(), (d == 0).sum()]
        early = np.exp(-d[d < 0] / 13) - 1
        late = np.exp(d[d > 0] / 10) - 1
        np.testing.assert_allclose(
            [s.early_cost, s.late_cost, s.nasa, s.nasa_mean, s.bias, s.rmse, s.mae, s.r2],
            [
                early.sum(),
                late.sum(),
                early.sum() + late.sum(),
                (early.sum() + late.sum()) / len(d),
                d.mean(),
                np.sqrt((d * d).mean()),
                d.abs().mean(),
                1 - d.dot(d) / ((y - y.mean()) ** 2).sum(),
            ],
        )
        if s.target == "raw":
            per = engines[(engines.model == s.model) & (engines.split == s.split)]
            np.testing.assert_allclose(
                [
                    per.nasa.sum(),
                    np.average(per.rmse**2, weights=per.n),
                    np.average(per.mae, weights=per.n),
                ],
                [s.nasa, s.rmse**2, s.mae],
            )
    meta = json.loads((e.t.OUT / "manifest.json").read_text())
    for r in pd.read_csv(e.REPORT / "runtime.csv").itertuples():
        times = np.load(e.LOCAL / f"{r.model}_ms.npy")
        assert len(times) == 100 and times.min() > 0
        np.testing.assert_allclose([r.median_ms, r.p95_ms], np.percentile(times, [50, 95]))
        assert r.fit_s == pytest.approx(meta["models"][r.model]["seconds"])
    np.testing.assert_allclose(
        e.bootstrap(rows), pd.read_csv(e.REPORT / "bootstrap.csv", index_col=0)
    )
