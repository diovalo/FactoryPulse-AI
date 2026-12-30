# FactoryPulse AI

**Industrial predictive maintenance and machine learning operations**

How many operating cycles remain before a simulated turbofan fails? FactoryPulse estimates remaining useful life (RUL) from sensor histories, compares five models and lets you investigate a prediction as the history unfolds.

[Watch the 26-second demo](docs/media/tour.gif) · [Explore all eight screens](docs/TOUR.md) · [Read the model card](docs/MODEL_CARD.md) · [Run locally](#run-locally)

[![Fleet Overview at cycle 149 with predicted remaining life and simulated alerts for 20 validation engines](docs/media/fleet.png)](docs/TOUR.md)

**Scope** — Educational simulator using NASA C-MAPSS FD001. The dashboard replays historical benchmark data. It has no certification or authority for aircraft maintenance or safety decisions.

## What the benchmark shows

XGBoost achieved **14.36 cycles RMSE** on the official test. Its advantage over Random Forest was only 0.12 cycles. A paired bootstrap gives a 95% interval of −0.92 to +0.67 cycles for the RMSE difference, so the ranking alone gives little evidence of a reliable advantage.

| Model | Validation RMSE | Test RMSE | Test MAE | Test R² | Test NASA sum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mean baseline | 51.928 | 41.981 | 36.072 | −0.021 | 20301.74 |
| Linear regression | 28.577 | 18.410 | 15.293 | 0.804 | 546.02 |
| Random Forest | 24.917 | 14.473 | 10.607 | 0.879 | 357.27 |
| XGBoost | 24.484 | 14.356 | 10.590 | 0.881 | 337.15 |
| PyTorch LSTM | 24.869 | 16.147 | 12.627 | 0.849 | 467.59 |

All models use fixed settings. No hyperparameter tuning was done.

The table preserves the original seed 42 results. Across [five independent LSTM fits](reports/lstm-seeds/README.md), official test RMSE averaged **15.592 cycles** (sample SD 0.417, range 15.111–16.147). Validation RMSE averaged **25.027 cycles** (sample SD 0.211, range 24.786–25.312). The engine split stayed fixed.

[Recorded scores](reports/fd001/scores.csv) use uncapped truth. Training capped RUL at 125 cycles. Validation covers 3,272 overlapping windows on 20 engines. The official test scores one endpoint per engine on 100 separate engines. RMSE and MAE are in cycles. Lower NASA cost is better and overestimating life costs more. See the [full comparison, error plots and intervals](reports/fd001/README.md).

## Design decisions

- **Hold out entire engines.** Two consecutive 30-cycle windows share 29 readings. Keeping each engine in one partition tests whether the model generalizes to a different engine.
- **Cap training labels at 125 cycles.** Early sensor readings give little indication of how far away failure is. The cap treats long horizons alike during training. Scoring against uncapped lifetimes makes the cost of that choice visible.
- **Select on validation RMSE.** The [registry policy](reports/mlops/README.md) gives extra weight to large errors through RMSE. XGBoost ranked first on that measure. Only one of the [five LSTM runs](reports/lstm-seeds/scores.csv) had a lower validation MAE than XGBoost (16.930 cycles for seed 42 versus 17.034 for XGBoost). The five runs averaged 17.275 cycles. The official test leaves the ordering of XGBoost and Random Forest uncertain.

## Architecture

```mermaid
flowchart TD
    A["NASA FD001 archive"] --> B["Hash and schema checks"]
    B --> C["80 training engines • train-only scaling"]
    B --> D["20 validation engines"]
    C --> E["70 features or 30 × 14 sequences"]
    E --> F["Five frozen fits"]
    D --> G["Validation and replay checks"]
    F --> G
    G --> H["MLflow registry and champion alias"]
    B --> I["100 official endpoints"]
    I --> J["Benchmark report"]
    F --> J
    H --> K["TreeSHAP and batch drift reports"]
    D --> L["PostgreSQL replay store"]
    H --> L
    L --> M["FastAPI"]
    K --> M
    H --> M
    J --> M
    M --> N["React and TypeScript dashboard"]
```

[Data and feature definitions](docs/FD001.md) · [Training and replay](docs/TRAINING.md) · [TreeSHAP analysis](reports/explain/README.md) · [API examples](docs/API.md) · [Dashboard controls](frontend/README.md)

## Run locally

Use an x86-64 machine with Linux containers, Docker Compose and BuildKit. In PowerShell 7.4+ run these commands from the repository root. Reserve loopback ports 5433, 5001, 8001 and 5174 or [override them before starting](docs/QUALITY.md).

```powershell
./scripts/stack.ps1 up
./scripts/stack.ps1 check
```

The first run downloads the official archive, trains on CPU, registers models, builds explanations and seeds PostgreSQL. Allow time for the container builds and Random Forest explanations. Open the [dashboard](http://127.0.0.1:5174), [Swagger UI](http://127.0.0.1:8001/docs) or [MLflow](http://127.0.0.1:5001). Run `./scripts/stack.ps1 stop` to preserve the volumes. Keep the generated `.env` private and services on loopback.

[Linux deployment and clean-clone verification](docs/QUALITY.md) · [Native Windows and CUDA](docs/NATIVE.md) · [CI workflow](.github/workflows/quality.yml)

The checked-in reports describe the reference run. Fresh builds create their own registry, reports and model files in Docker volumes. Hardware and library differences can change results.
