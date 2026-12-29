import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from factorypulse.api import main
from factorypulse.api.service import SENSORS

http = TestClient(main.app)
prefix = "/api/v1"


def get(path):
    response = http.get(prefix + path)
    assert response.status_code == 200, response.text[:300]
    return response.json()


def test_contract():
    assert http.get("/health").headers["x-request-id"]
    assert http.get("/docs").status_code == 200
    assert len(http.get("/openapi.json").json()["paths"]) >= 15
    assert (
        http.post(prefix + "/predictions/batch", json={"engines": [3, 3], "cycle": 100}).status_code
        == 422
    )
    assert http.get(prefix + "/engines/3?cycle=29").status_code == 422
    assert http.get(prefix + "/engines/3/sensors?start=33&end=15").status_code == 422
    assert http.post(prefix + "/predictions", json={"engine": 3, "readings": []}).status_code == 422


def test_sanitized_error(monkeypatch):
    def failed(*args, **kwargs):
        raise SQLAlchemyError("private_url")

    monkeypatch.setattr(main, "rows", failed)
    response = http.get(prefix + "/monitoring/drift")
    assert response.status_code == 503 and "private_url" not in response.text


@pytest.mark.integration
class TestReplay:
    def test_dashboard(self):
        assert http.get("/ready").json()["status"] == "ready"
        fleet = get("/fleet/summary")
        engines = get("/engines")
        assert fleet["total"] == len(engines) == sum(fleet["counts"].values()) == 20
        assert get("/engines/3") == engines[0]
        alerts = get("/maintenance/alerts")
        assert len(alerts) == 20 - fleet["counts"]["normal"]
        assert all(d["prediction"] <= 40 for d in alerts)
        assert len(get("/engines?status=critical")) == fleet["counts"]["critical"]
        assert len(get("/models/metrics")) == 5
        assert len(get("/models/versions")["versions"]) == 5
        assert len(get("/models/metrics?version=4")[0]["metrics"]["scores"]) == 4
        assert len(get("/explanations/global?version=4")["importance"]["features"]) == 70
        assert len(get("/monitoring/drift")) == 2

    def test_missing(self):
        for path, status in [
            ("/engines/1", 404),
            ("/engines/3/prediction?cycle=999", 404),
            ("/engines/3?version=99999", 404),
            ("/engines/3/explanation?version=1", 409),
        ]:
            assert http.get(prefix + path).status_code == status

    @pytest.mark.parametrize("version", [1, 2, 3, 4, 5])
    def test_inference(self, version):
        query = f"?cycle=100&version={version}"
        expected = get("/engines" + query)
        ids = [expected[-1]["engine"], 3]
        single = get("/engines/3/prediction" + query)
        response = http.post(
            prefix + "/predictions/batch", json={"engines": ids, "cycle": 100, "version": version}
        )
        assert response.status_code == 200, response.text
        actual = response.json()
        assert [x["engine"] for x in actual] == ids
        assert actual[1]["prediction"] == pytest.approx(single["prediction"], abs=0.0002)
        for x, y in zip(actual, [expected[-1], expected[0]], strict=True):
            assert x["version"] == version and x["cycle"] == 100
            assert x["prediction"] == pytest.approx(y["prediction"], abs=0.0002)

    def test_custom(self):
        history = get("/engines/3/sensors?end=149")["history"]
        assert len(history) == 149 and len(history[0]["readings"]) == 24
        body = {
            "engine": 3,
            "readings": [
                {"cycle": h["cycle"], **{k: h["readings"][k] for k in SENSORS}} for h in history
            ],
        }
        for v in (3, 4):
            cached = get(f"/engines/3/explanation?version={v}&cycle=149")
            pred = http.post(prefix + f"/predictions?version={v}", json=body).json()
            assert pred["prediction"] == pytest.approx(cached["prediction"], abs=0.0002)
            live = http.post(prefix + f"/explanations?version={v}", json=body).json()
            exp = live["explanation"]
            assert exp["sensors"] == pytest.approx(cached["explanation"]["sensors"], abs=0.001)
            assert exp["base"] + sum(exp["features"].values()) == pytest.approx(
                pred["prediction"], abs=0.001
            )
        report = http.post(prefix + "/monitoring/drift", json=body).json()
        assert report["rows"] == 120 and len(report["distances"]) == 15
        body["readings"][2]["cycle"] = 8
        assert http.post(prefix + "/predictions", json=body).status_code == 422
