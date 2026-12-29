# Windows native development

Use PowerShell 7.4+, the Windows launcher with native CPython 3.13 x64 and Docker Desktop running Linux containers. Run from the repository root in a clean shell without overrides for Compose or uv. Keep ports 5433 and 5001 free.

```powershell
./scripts/setup.ps1 -Device cpu
```

For a compatible NVIDIA system, use these commands instead.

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

Continue with [data preparation](FD001.md), [training](TRAINING.md), [evaluation](../reports/fd001/README.md), [registration and monitoring](../reports/mlops/README.md), [SHAP](../reports/explain/README.md), [API setup](API.md) and [the dashboard](../frontend/README.md) in order.
