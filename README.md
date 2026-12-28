# FactoryPulse AI

Industrial predictive maintenance and machine learning operations platform. Phase 1 provides local infrastructure for an educational simulator. It has no aircraft maintenance or safety decision capability.

## Windows quick start

Use PowerShell 7.4+, the Windows launcher with native CPython 3.13 x64 and Docker Desktop running Linux containers. Run from the repository root in a clean shell without overrides for Compose or uv. Keep ports 5433 and 5001 free.

```powershell
./scripts/setup.ps1 -Device cpu
./scripts/verify.ps1
```

For this RTX 3050 system, use these commands instead.

```powershell
./scripts/setup.ps1 -Device cuda
./scripts/verify.ps1 -RequireCuda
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

Stop preserves volumes. Avoid volume removal and global Docker cleanup. The Python lock covers Windows AMD64 and Linux x86-64. Docker base tags track patch releases. Rebuild and verify after updates.

Verification checks package consistency, formatting, lint, imports, CPU tensors, available CUDA, settings, JSON logging, transactional database access, role isolation and MLflow artifact round trips. Each integration run retains a small probe in the factorypulse-infrastructure experiment. These runs contain no model metrics. Run integration tests only after both health checks pass.

## Phase 2 — FD001

See [FD001 engineering and EDA](docs/FD001.md) for official NASA ingestion, verification commands, sensor findings and the aligned array format. Generate local charts and datasets with `python -m factorypulse.fd001` using the project interpreter. Training, application endpoints and the dashboard are later work. The original requirements are in [PROJECT_BRIEF.txt](PROJECT_BRIEF.txt).
