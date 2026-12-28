# FD001 evaluation of frozen Phase 3 models

XGBoost had the lowest official RMSE, MAE and asymmetric cost. Its 0.12-cycle RMSE advantage over Random Forest is small. A paired percentile bootstrap of 100 engines (10,000 draws, seed 42) gives a 95% interval of −0.92 to +0.67 cycles for XGBoost minus Forest. This exploratory comparison conditions on the fitted models and excludes retraining variability. No model was tuned or promoted.

## Official test

One final observed window per engine, matched in unit order to the 100 supplied [NASA FD001 labels](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data). Errors and bias are in cycles. Positive errors overestimate life and imply late warnings.

| Model | RMSE | MAE | R² | NASA sum | Bias | Early / late |
|---|---:|---:|---:|---:|---:|---:|
| Mean baseline |41.981|36.072|−0.021|20301.74|5.96|55 / 45|
| Linear regression |18.410|15.293|0.804|546.02|2.33|44 / 56|
| Random Forest |14.473|10.607|0.879|357.27|1.78|42 / 58|
| XGBoost |14.356|10.590|0.881|337.15|0.48|44 / 56|
| LSTM |16.147|12.627|0.849|467.59|2.63|36 / 64|

![Official actual versus predicted RUL and signed errors](official.png)

XGBoost's 56 late predictions contributed 189.55 of 337.15 penalty points. Engine 15 had its largest late error at +35.95 cycles. The LSTM overestimated life on 64 engines, accounting for 354.86 of 467.59 points. Linear regression returned five physically impossible negative estimates. All outputs were preserved without clipping.

## Validation

20 separate engines, 3,272 overlapping 30-cycle windows. Each window has equal weight, giving longer trajectories greater influence. These are correlated observations. Neither NASA totals nor error differences across partitions represent a like-for-like comparison.

| Model | RMSE | MAE | R² | NASA sum | Bias | Early / late |
|---|---:|---:|---:|---:|---:|---:|
| Mean baseline |51.928|43.638|−0.002|3536345.63|−2.56|1632 / 1640|
| Linear regression |28.577|22.613|0.696|116756.99|−1.01|1438 / 1834|
| Random Forest |24.917|17.225|0.769|125611.76|−3.87|1451 / 1821|
| XGBoost |24.484|17.034|0.777|111112.32|−3.88|1591 / 1681|
| LSTM |24.869|16.930|0.770|127373.36|−5.22|1645 / 1627|

![Validation actual versus predicted RUL and signed errors](validation.png)

Teal marks early estimates and orange marks late ones. The dashed line indicates exact agreement. The LSTM had the lowest validation MAE. Training capped targets at 125 cycles while validation truth reaches 239. Long-life underestimates dominate validation cost for the tree models. As a sensitivity check, capping labels alone reduces XGBoost validation RMSE to 14.03 and official RMSE to 13.41. All headline scores use uncapped truth.

## Timing

| Model | Phase 3 fit (s) | Median CPU (ms) | p95 CPU (ms) |
|---|---:|---:|---:|
| Mean baseline |0.027|0.006|0.008|
| Linear regression |0.062|0.113|0.246|
| Random Forest |10.485|7.195|9.030|
| XGBoost |1.559|0.267|0.574|
| LSTM |26.371|0.281|0.630|

Original fit times include CUDA setup for the LSTM. Prediction used the first preprocessed validation example on CPU with a four-thread limit, 10 warmups and 100 timed calls. Loading, preprocessing and HTTP are excluded. Timing varies by machine and load. The tables record the initial evaluation snapshot.

## Audit and reproduction

From the repository root with Phase 2 and 3 artifacts present, run

```powershell
.\.venv\Scripts\python.exe -m factorypulse.evaluation
.\.venv\Scripts\python.exe -m pytest -q tests/test_evaluation.py
```

The evaluator verifies artifact hashes, compares the development split to the archive, reproduces validation predictions exactly and reconstructs test inputs with the saved scaler. For error d = prediction − truth, the [NASA score](https://doi.org/10.1088/2631-8695/aecc9f) sums exp(−d/13) − 1 for early errors and exp(d/10) − 1 otherwise. Lower is better. R² is undefined for a single endpoint and left blank in per-engine rows.

[Scores](scores.csv) include both target policies and directional costs. [Runtime](runtime.csv) and [bootstrap intervals](bootstrap.csv) retain full precision. Local artifacts/evaluation holds predictions.csv, engines.csv (600 model-engine summaries) and raw timings. Test outcomes are now known. Further tuning must stay on development engines and any future test reuse should be disclosed. Educational simulation only.
