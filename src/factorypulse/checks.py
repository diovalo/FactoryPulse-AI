"""Exercise package imports and tensor operations without fitting a model."""

import sys
from importlib import import_module

import torch

from factorypulse.config import Settings
from factorypulse.logging_config import configure_logging


def main(require_cuda: bool):
    log = configure_logging(Settings().log_level)
    for package in (
        "numpy",
        "scipy",
        "pandas",
        "sklearn",
        "xgboost",
        "shap",
        "mlflow",
        "evidently",
        "fastapi",
        "uvicorn",
        "alembic",
        "psycopg",
    ):
        import_module(package)
        log.info("Imported %s", package)
    if require_cuda and not torch.cuda.is_available():
        raise RuntimeError("CUDA required but unavailable")
    for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
        x = torch.ones((32, 32), device=device)
        if (x @ x).sum().item() != 32768:
            raise RuntimeError(f"Tensor check failed on {device}")
        log.info("PyTorch %s passed on %s", torch.__version__, device)


if __name__ == "__main__":
    main("True" in sys.argv[1:])
