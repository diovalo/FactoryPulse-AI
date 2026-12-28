# FD001 local model lifecycle

Run in PowerShell after Phase 3 with both Compose services healthy. The tracking server is [local MLflow](http://127.0.0.1:5001). Only load trusted model artifacts. The server is unauthenticated and packaged Python and joblib files can execute code.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m factorypulse.registry
& $python -m factorypulse.inference data/processed/fd001-v1/validation_cycles.parquet artifacts/latest.csv --version champion --latest
& $python -m factorypulse.monitoring
& $python -m pytest tests/test_mlops.py -q
```

## Experiment and registry

FactoryPulse-FD001 imports the frozen Phase 3 fits. Run timestamps represent import time. Fit durations and LSTM epoch losses come from the training manifest. The registry records parameters, package lock, dataset hashes, validation metrics and an MLflow input and output schema. No official endpoints are queried. Publishing reuses versions with the same fit, dependency and inference source fingerprint. Comparison runs record each decision. Version numbers and run IDs are local to the tracking store.

[Validation comparison](comparison.csv) covers 3,272 overlapping windows on 20 engines with uncapped truth. These development results were already known before the policy was written. This is a retrospective policy demonstration. Successful tracking, exact prediction replay from raw histories, positive R² and strict improvements over the naive model on RMSE, MAE and NASA sum are required. Rank eligible models by RMSE, then MAE and NASA sum. Changing an incumbent also requires matching data and lower RMSE. The previous alias preserves the displaced version. Promotion only changes the local champion alias. To replay a prior version pass its integer or previous when available. Run one publisher at a time.

## Inference

Use the locked project environment. Supply CSV or Parquet with positive integer engine, consecutive integer cycle starting at one and numeric s02, s03, s04, s07, s08, s09, s11, s12, s13, s14, s15, s17, s20, s21. Include at least 30 cycles per engine. No padding or future data. The registry packages feature engineering, training scaler and weights. Outputs contain engine, cycle, unbounded predicted cycles and resolved version. The default emits every eligible endpoint. --latest keeps one per engine. Specify a new output file on each invocation.

## Batch monitoring

[Measured results](monitoring.json) compare endpoint sensors and predicted cycles against the same model on the training cohort. A normalized Wasserstein distance of at least 0.20 flags a distribution for review. The scale is the reference population standard deviation. This illustrative threshold is uncalibrated. Population mix and overlapping windows affect distances. Each run stores an Evidently HTML report, per-column distances, labels matched and available performance metrics. Review flags manually. No automatic retraining.

| Scenario | Sensor alerts | Prediction distance | Prediction alert | RMSE |
|---|---:|---:|---|---:|
| Unchanged validation | 2 | 0.033 | No | 24.48 |
| Simulated bias | 6 | 0.580 | Yes | 38.99 |

Sensors 9 and 14 already differ on validation. The simulation adds two training standard deviations to 4 and 11 and subtracts two from 12 and 20 in memory. All four additionally trigger. Labels stay fixed to illustrate sensor measurement bias.

For new complete histories use `python -m factorypulse.monitoring --version champion --current readings.csv`. Add `--labels outcomes.csv` for delayed outcomes keyed uniquely by engine and cycle with uncapped rul. Replay with the same pinned version for delayed labels. Only matched endpoints contribute. No labels means no performance claims. The training reference must match the registered dataset. Reports are stored under artifacts/mlops by run ID and in MLflow. Use batch invocation as needed. No scheduler or public service is started.
