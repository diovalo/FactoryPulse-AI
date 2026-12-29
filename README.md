# FactoryPulse AI

Industrial predictive maintenance and machine learning operations platform. Phase 1 provides local infrastructure for an educational simulator. It has no aircraft maintenance or safety decision capability.

## Clean checkout

Run `./scripts/stack.ps1 up` in PowerShell 7.4+ with Docker Desktop running Linux containers. This builds the complete CPU stack from the official dataset, including training, registration and explanations. Allow time for this first build. Use `./scripts/stack.ps1 check` once healthy. See [engineering checks and reproducibility](docs/QUALITY.md) for Linux, ports and prerequisites.

## Windows native development

Use PowerShell 7.4+, the Windows launcher with native CPython 3.13 x64 and Docker Desktop running Linux containers. Run from the repository root in a clean shell without overrides for Compose or uv. Keep ports 5433 and 5001 free.

```powershell
./scripts/setup.ps1 -Device cpu
```

For this RTX 3050 system, use these commands instead.

```powershell
./scripts/setup.ps1 -Device cuda
```

Setup installs uv into .tools, syncs .venv from uv.lock and starts the factorypulse Compose project. Changing device replaces the torch build in .venv. Use .venv/Scripts/python.exe directly or select it in VS Code. Bare python may resolve to MSYS2. The CUDA profile uses cu130 and can also execute CPU operations.

## Local services

| Service | Address | Storage |
| --- | --- | --- |
| PostgreSQL 17 | 127.0.0.1 port 5433 | factorypulse_pgdata |
| [MLflow](http://127.0.0.1:5001) | 127.0.0.1 port 5001 | factorypulse_mlflow database and factorypulse_mlflow_artifacts volume |

Settings in src/factorypulse/config.py provide the SQLAlchemy URL and MLflow tracking URI. Use the tracking URI explicitly with MlflowClient. The server proxies artifacts. Only the server connects to its tracking database. The application role owns the separate factorypulse database. Neither role can connect to the other's database.

Setup generates random hex passwords once in .env. Keep that file private and retain it with the local volumes. Database initialization runs on first volume creation only. Editing a password in .env does not rotate existing credentials. Avoid printing resolved Compose configuration. Local Docker administrators can inspect container environments. MLflow has no application authentication. Keep these ports on loopback on a trusted workstation.

## Operations

```powershell
docker compose -p factorypulse ps
docker compose -p factorypulse stop
docker compose -p factorypulse up -d --wait
./.venv/Scripts/python.exe -m pytest -m "not integration"
```

Stop preserves volumes. Avoid volume removal and global Docker cleanup. The Python lock covers Windows AMD64 and Linux x86-64. Docker bases are pinned by digest. Run `./scripts/verify.ps1` after the native training, registry, explanation and database setup steps.

Verification checks package consistency, formatting, lint, imports, CPU tensors, available CUDA, settings, JSON logging, transactional database access, role isolation and MLflow artifact round trips. Each integration run retains a small probe in the factorypulse-infrastructure experiment. These runs contain no model metrics. Run integration tests only after both health checks pass.

## Phase 2 — FD001

See [FD001 engineering and EDA](docs/FD001.md) for official NASA ingestion, verification commands, sensor findings and the aligned array format. Generate local charts and datasets with `python -m factorypulse.fd001` using the project interpreter.

## Phase 3 — FD001 model training

After Phase 2, run the following in PowerShell. These commands use only the processed training and validation data.

```powershell
.\.venv\Scripts\python.exe -m factorypulse.training
.\.venv\Scripts\python.exe -m pytest -q tests/test_training.py
```

Training selects CUDA when available for the LSTM. Pass `--device cpu` for CPU execution. The default destination is `artifacts/fd001-v1`. Existing runs are protected. Use `--out artifacts/replay` for another independent run. The artifact tests use the default directory. Running the full Phase 2 tests separately reads the NASA archive including the test partition.

See [model training](docs/TRAINING.md) for target policy, architecture, replay checks and artifact handling.

## Phase 4 — Scientific evaluation

[FD001 validation and official results](reports/fd001/README.md) include model comparisons, error plots, timing and reproduction instructions.

## Phase 5 — Local MLOps

[Registry, inference and batch monitoring](reports/mlops/README.md) covers publication, validation gates, pinned prediction and drift reports.

## Phase 6 — Explainable AI

[TreeSHAP results and reproduction](reports/explain/README.md) connect global model importance, individual sensor contributions and degradation trends for XGBoost and Random Forest.

## Phase 7 — FastAPI backend

[Startup, routes and examples](docs/API.md) cover the PostgreSQL replay, MLflow inference, SHAP, drift and simulated maintenance alerts. Open [Swagger UI](http://127.0.0.1:8001/docs) while the local API is running.

## Phase 8 — Industrial dashboard

[Setup and replay controls](frontend/README.md) for all eight workspaces. Open the [local dashboard](http://127.0.0.1:5174) with Vite and FastAPI running.
