# FactoryPulse HTTP API

This local educational simulator replays the 20 FD001 validation engines. Never use these estimates to make aircraft maintenance decisions. The API has no authentication. Bind only to loopback and use trusted local MLflow artifacts.

## Start and verify

Use the repository root and the locked Windows environment. Prerequisites include Docker Desktop, generated Phase 2–6 products, and the same MLflow registry referenced by reports/mlops/comparison.csv. A fresh clone needs those phases run in order, including SHAP computation. The setup command starts the dedicated Compose services, applies Alembic and seeds the application database before running Uvicorn.

```powershell
./scripts/api.ps1 -Setup
```

With the database ready and Compose running, use `./scripts/api.ps1` for subsequent starts. Stop the foreground process with Ctrl+C. Do not start a second copy on an occupied port. Run these checks in a separate terminal.

```powershell
./.venv/Scripts/python.exe -m alembic current
./.venv/Scripts/python.exe -m pytest -q tests/test_api.py
Invoke-RestMethod http://127.0.0.1:8001/ready
```

[Swagger UI](http://127.0.0.1:8001/docs) · [OpenAPI JSON](http://127.0.0.1:8001/openapi.json) · [ReDoc](http://127.0.0.1:8001/redoc)

## Routes

GET /health checks liveness. GET /ready requires the seeded champion replay, PostgreSQL and a loadable MLflow champion. The following routes use the /api/v1 prefix.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /fleet/summary | Simulation time, fleet counts and ended histories |
| GET | /engines | Replay snapshots with optional status filter |
| GET | /engines/{engine} | Engine snapshot with resolved cycle and version |
| GET | /engines/{engine}/sensors | All 21 sensor values and three settings, inclusive start and end |
| GET | /engines/{engine}/prediction | Live inference through the exact requested cycle |
| POST | /predictions/batch | Ordered live inference for 1–20 unique replay engines |
| POST | /predictions | Latest prediction for supplied sensor history |
| GET | /models/versions | Seeded versions, run IDs, validation digest and current champion |
| GET | /models/metrics | Phase 4 validation and official scores by target policy, and timings |
| GET | /explanations/global | Mean absolute SHAP by feature and sensor |
| GET | /engines/{engine}/explanation | Saved signed contributions at an exact cycle |
| POST | /explanations | Live TreeSHAP for a supplied history |
| GET | /monitoring/drift | Saved Phase 5 validation and explicitly simulated bias reports |
| POST | /monitoring/drift | Live training-reference distances for a supplied history |
| GET | /maintenance/alerts | Simulated warnings ordered by predicted remaining cycles |

## Replay and inference rules

Cycle defaults to 125 for snapshots and stored-engine inference. A snapshot holds the last observation when replay passes an engine's final cycle. Check the returned cycle for staleness. Explicit prediction and SHAP lookups require an existing endpoint. Sensor history defaults to the full trajectory. Set end to the playback cycle to avoid displaying future readings.

Alert thresholds are illustrative choices. Critical means predicted RUL at or below 15 cycles. Warning covers values above 15 up to 40. Other estimates are normal. Predictions are unclipped.

Omit version to resolve the current champion, or specify an integer registry version. Batch requests put version in the body. Metrics default to all seeded versions. The single-process service caches models by immutable version and serializes model operations. Initial calls can take longer. The registry run ID and parity tag must match the imported snapshot. Use a new version for a different fit. Imports are atomic and additive for this one FD001 snapshot. Repeating an import skips existing keys. There is no automatic registry synchronization.

```powershell
$api = 'http://127.0.0.1:8001/api/v1'
Invoke-RestMethod "$api/engines/3/prediction?cycle=149"
Invoke-RestMethod "$api/predictions/batch" -Method Post -ContentType application/json -Body '{"engines":[3],"cycle":100}'
```

For POST /predictions, /explanations and /monitoring/drift, supply an engine integer and a readings array. Each object contains cycle and the 14 raw retained sensor fields listed in the OpenAPI Reading schema. Use consecutive cycles starting at one, 30–1,000 observations, finite readings and no labels. The following client reuses authentic history.

```powershell
$history = (Invoke-RestMethod "$api/engines/3/sensors?end=149").history
$readings = foreach ($item in $history) {
    $row = @{cycle=$item.cycle}
    foreach ($s in 's02','s03','s04','s07','s08','s09','s11','s12','s13','s14','s15','s17','s20','s21') {
        $row[$s] = $item.readings.$s
    }
    $row
}
$body = @{engine=3; readings=@($readings)} | ConvertTo-Json -Depth 5
Invoke-RestMethod "$api/explanations" -Method Post -ContentType application/json -Body $body
```

SHAP is available for the two tree versions and explains predictive associations. Drift needs at least 59 cycles to form 30 windows. A normalized Wasserstein distance of 0.20 flags a distribution for review. A constant reference prediction has no standardized distance and returns a null prediction alert. Single-engine comparisons to the whole training population can reflect operating age or engine differences. Live requests do not persist submitted histories or create monitoring runs. Use the Phase 5 monitor for durable reports and delayed labels.

Invalid requests return 422, unavailable records 404, unsupported explanations 409 and dependency failures 503. Unexpected errors return a generic 500. Match X-Request-ID with JSON logs. Request bodies and credentials are excluded from access logs. Browser access is enabled for local development origins on port 5174.
