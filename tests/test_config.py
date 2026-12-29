import json
import logging

import pytest
from pydantic import ValidationError

from factorypulse.config import Settings
from factorypulse.logging_config import JsonFormatter


def test_local_defaults(monkeypatch):
    for name in ("DB_PORT", "MLFLOW_PORT", "CONTAINER_NETWORK"):
        monkeypatch.delenv(name, raising=False)
    password = "a" * 64
    settings = Settings(_env_file=None, app_password=password)
    assert settings.tracking_uri == "http://127.0.0.1:5001"
    assert settings.database_url.port == 5433
    assert settings.database_url.host == "127.0.0.1"
    assert password not in repr(settings) + str(settings.database_url)


@pytest.mark.parametrize("port", [0, 65536])
def test_bad_port(port):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_port=port, app_password="x" * 64)


def test_log():
    record = logging.LogRecord("factorypulse", logging.INFO, "", 1, "ready %s", ("now",), None)
    data = json.loads(JsonFormatter().format(record))
    assert data["message"] == "ready now"
    assert data["level"] == "INFO"
