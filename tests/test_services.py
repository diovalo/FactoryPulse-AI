from pathlib import Path
from uuid import uuid4

import pytest
from mlflow import MlflowClient
from sqlalchemy import create_engine, text

from factorypulse.config import Settings

pytestmark = pytest.mark.integration


def test_database():
    with create_engine(Settings().database_url).connect() as conn:
        assert conn.execute(text("select current_database(), current_user")).one() == (
            "factorypulse",
            "factorypulse",
        )
        assert not conn.scalar(
            text("select has_database_privilege('factorypulse_mlflow','CONNECT')")
        )
        assert not conn.scalar(
            text("select has_database_privilege('tracking','factorypulse','CONNECT')")
        )
        conn.execute(text("create temporary table readiness (value int)"))
        conn.execute(text("insert into readiness values (1)"))
        assert conn.scalar(text("select value from readiness")) == 1


def test_tracking(tmp_path):
    client = MlflowClient(tracking_uri=Settings().tracking_uri)
    name = "factorypulse-infrastructure"
    exp = client.get_experiment_by_name(name)
    eid = exp.experiment_id if exp else client.create_experiment(name)
    run = client.create_run(eid, run_name="artifact-roundtrip")
    rid = run.info.run_id
    token = uuid4().hex
    try:
        assert run.info.artifact_uri.startswith("mlflow-artifacts:")
        client.log_param(rid, "probe", token)
        client.log_text(rid, token, "probe.txt")
        assert client.get_run(rid).data.params["probe"] == token
        assert Path(client.download_artifacts(rid, "probe.txt", str(tmp_path))).read_text() == token
    except Exception:
        client.set_terminated(rid, status="FAILED")
        raise
    client.set_terminated(rid)
