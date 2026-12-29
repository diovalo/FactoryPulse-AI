# Reproducing FactoryPulse

Start with a clean checkout on x86-64, Docker Engine with Linux containers, BuildKit and current Compose v2 or newer. Allow several GB of RAM and ample disk for images and build cache. Initial setup needs access to package registries and NASA. Training and TreeSHAP can take many minutes. The CPU services each have a three CPU and 4 GiB limit. No GPU or host Python environment is needed on Windows.

## PowerShell 7.4+

```powershell
./scripts/stack.ps1 up
./scripts/stack.ps1 status
./scripts/stack.ps1 check
./scripts/stack.ps1 stop
```

## Linux

Run from the root with Python 3 installed.

```bash
export COMPOSE_PROJECT_NAME=factorypulse-full COMPOSE_FILE=compose.yaml:compose.full.yaml
python3 scripts/init_env.py
docker compose config --quiet
docker compose --parallel 1 up --build -d --wait --wait-timeout 2400
docker compose exec -T api uv pip check --python .venv/bin/python
docker compose exec -T api python -m factorypulse.fd001 --verify
docker compose exec -T -e FACTORYPULSE_REQUIRE_ALL=1 api python -m pytest -q -p no:cacheprovider
docker compose stop
```

Before stopping, open the [dashboard](http://127.0.0.1:5174), [API readiness](http://127.0.0.1:8001/ready) and [MLflow](http://127.0.0.1:5001). PostgreSQL listens on loopback port 5433. Set WEB_PORT, API_PORT, MLFLOW_PORT and DB_PORT in the shell before startup to avoid conflicts with native development. Keep the same overrides throughout. For another independent rebuild, use a unique Compose project name with the Linux commands or change the explicit project argument in the PowerShell invocation of Docker.

Both launchers preserve existing .env files. Keep generated credentials with the matching database volume. Never commit credentials or publish rendered Compose configuration. The stack is for trusted local access. Docker administrators can inspect container environments.

## Startup and recovery

Use the full stack for a private workstation demo. The API and MLflow have no login layer. Avoid public ingress. Keep a second shell open in the repository root for these checks. On Linux use the same exported Compose variables and omit the explicit project and file arguments.

```powershell
docker compose -p factorypulse-full -f compose.yaml -f compose.full.yaml logs --tail 20 bootstrap
Invoke-RestMethod http://127.0.0.1:8001/ready
Invoke-RestMethod http://127.0.0.1:5174/ready
```

Both readiness routes should report the same champion and healthy PostgreSQL and MLflow dependencies. Substitute your actual published ports. If the backend is ready but the dashboard route fails, inspect the dashboard container and its nginx upstream. If bootstrap fails, check the first failed module, available disk and network access. Preserve the archive checksum check on retries.

PostgreSQL and MLflow must pass health checks first. The bootstrap job applies migrations, checks the official FD001 data, trains the five models on CPU, evaluates, registers, monitors, generates explanations and seeds the API. A successful bootstrap exits with code zero. API readiness then gates the nginx dashboard. Use Compose logs for bootstrap to diagnose failures. Retry startup after resolving network errors. The model directory and completion marker allow reuse on subsequent starts. Keep database, MLflow, dataset, model and report volumes together. Use fresh volumes for changes to model inputs or training code. Host reports describe the original run. New reports remain in the project volume. Numeric results may vary by platform.

## Verification

Run `python scripts/test_quality.py` and `python scripts/quality.py` after staging. The scanner checks index blobs for restricted paths and common credential patterns. It cannot recognize every secret or remove leaked values from history. Revoke exposed credentials immediately.

The GitHub workflow checks the Python lock and Ruff formatting and lint, installs frontend packages from the lock, builds the full stack and requires zero skipped Python tests. Coverage includes engine splits, causal features, model signatures, database and registry operations and API responses. The hosted runner needs outbound access and Chrome. Only CI removes its disposable volumes.

To repeat the browser checks with the stack running, use Node 22.14 and Chrome. In frontend run `npm ci`, `npm run lint`, `npm test` and `npm run build`. Set E2E_URL to the dashboard origin in your shell and run `npm run e2e`. Without that variable Playwright starts a local preview for native development.
