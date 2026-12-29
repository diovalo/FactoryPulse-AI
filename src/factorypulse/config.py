from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )
    app_password: SecretStr = Field(min_length=32)
    container_network: bool = False
    db_port: int = Field(default=5433, ge=1024, le=65535)
    mlflow_port: int = Field(default=5001, ge=1024, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username="factorypulse",
            password=self.app_password.get_secret_value(),
            host="db" if self.container_network else "127.0.0.1",
            port=self.db_port,
            database="factorypulse",
        )

    @property
    def tracking_uri(self) -> str:
        if self.container_network:
            return "http://mlflow:5000"
        return f"http://127.0.0.1:{self.mlflow_port}"
