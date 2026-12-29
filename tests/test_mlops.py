import json

import numpy as np
import pandas as pd
import pytest

from factorypulse import registry as r
from factorypulse.monitoring import distances, performance
from factorypulse.serving import prepare


def test_gate():
    table = pd.DataFrame(
        {
            "rmse": [10, 7, 8],
            "mae": [8, 6, 6],
            "nasa": [20, 9, 10],
            "r2": [0, 0.7, 0.6],
            "verified": [True, True, True],
        },
        index=["naive", "first", "second"],
    )
    assert r.policy(table)[1] == "first"
    table.loc["first", "verified"] = False
    assert r.policy(table)[1] == "second"
    table["r2"] = -1
    with pytest.raises(ValueError):
        r.policy(table)


def test_partial_labels():
    pred = pd.DataFrame({"engine": [1, 2], "cycle": [31, 31], "prediction": [10, 20]})
    assert performance(pred, None) == {"labeled": 0}
    labels = pd.DataFrame({"engine": [2], "cycle": [31], "rul": [18]})
    stats = performance(pred, labels)
    assert stats["labeled"] == 1 and stats["observed_rmse"] == 2
    assert "observed_r2" not in stats
    with pytest.raises(ValueError):
        performance(pred, pd.concat([labels, labels]))


def test_drift():
    df = pd.DataFrame({"prediction": [0.0, 2.0]})
    assert distances(df, df)["prediction"] == 0
    assert distances(df, df + 2)["prediction"] == 2


def test_schema():
    frame = pd.DataFrame({"engine": 1, "cycle": np.arange(1, 31), "s04": 1.0})
    for invalid in [
        frame.iloc[:-1],
        frame.iloc[::-1],
        frame.assign(s04=np.inf),
        frame.drop(columns="s04"),
    ]:
        with pytest.raises(ValueError):
            prepare(invalid, {"sensors": ["s04"]})


@pytest.mark.integration
def test_live_registry():
    client = r.connect()
    versions = client.search_model_versions(f"name='{r.NAME}'")
    if not versions:
        pytest.skip("Publish candidates first")
    table = pd.read_csv(r.REPORT / "comparison.csv", index_col="model")
    for name, row in table.iterrows():
        reg = client.get_model_version(r.NAME, str(row.version))
        assert reg.tags["candidate"] == name and reg.tags["parity"] == "verified"
        run = client.get_run(reg.run_id)
        assert run.info.status == "FINISHED"
        assert len(run.inputs.dataset_inputs) == 2
        assert run.data.metrics["val_rmse"] == pytest.approx(row.rmse)
        assert run.data.params["cap_cycles"] == "125"
    winner = table[table.selected].iloc[0]
    assert client.get_model_version_by_alias(r.NAME, "champion").version == str(winner.version)
    frame = pd.read_parquet(r.t.DATA / "validation_cycles.parquet")
    state = json.loads((r.t.OUT / "scaler.json").read_text())
    frame = frame[["engine", "cycle", *state["sensors"]]]
    output = r.infer(client, r.NAME, "champion", frame)
    frozen = pd.read_csv(r.t.OUT / "validation.csv", float_precision="round_trip")
    np.testing.assert_array_equal(output.prediction, frozen[winner.name])
    if (r.REPORT / "monitoring.json").exists():
        normal, shift = json.loads((r.REPORT / "monitoring.json").read_text())
        assert not normal["prediction_alert"] and shift["prediction_alert"]
        assert shift["observed_rmse"] > normal["observed_rmse"]
        for report in [normal, shift]:
            assert (
                client.get_run(report["run_id"]).data.metrics["observed_rmse"]
                == report["observed_rmse"]
            )
            assert "drift.html" in [a.path for a in client.list_artifacts(report["run_id"])]
