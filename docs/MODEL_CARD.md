# Model card · FD001 remaining useful life

**Reference release** — XGBoost, local registry version 4, selected in the [recorded comparison](../reports/mlops/comparison.csv). Version IDs and the champion alias belong to a specific MLflow store. Resolve and record the actual version before comparing runs.

## Intended use

Estimate cycles remaining at an observed endpoint for educational experiments on NASA C-MAPSS FD001. The dashboard replays validation engines. No field trials, airworthiness assessment, safety certification or cost validation support operational use.

## Data and interface

- [NASA FD001](FD001.md) represents one operating condition and simulated high-pressure compressor degradation. The development split uses seed 42 and holds out whole engines.
- Supply a contiguous engine history from cycle one with at least 30 cycles. The [serving contract](../src/factorypulse/contracts.py) requires engine and cycle identifiers plus S02, S03, S04, S07, S08, S09, S11, S12, S13, S14, S15, S17, S20 and S21. Preserve the source measurement scales.
- Fourteen current readings plus four derived values per sensor give 70 features. The initial reading matters for the change feature. Scaling uses only training cycles. Engine identifiers and absolute cycle numbers are excluded from the model matrix.
- [Training](TRAINING.md) fits 200 histogram trees of depth 5 with learning rate 0.05 and squared error on 14,459 examples. The target is the smaller of true RUL and 125 cycles. The output is an unclipped point estimate in cycles. It carries no calibrated interval.

## Evaluation and selection

| Uncapped truth | Engines | Endpoints | RMSE | MAE | R² | Mean signed error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation | 20 | 3,272 | 24.484 | 17.034 | 0.777 | −3.875 |
| Official test | 100 | 100 | 14.356 | 10.590 | 0.881 | +0.478 |

Errors use prediction minus truth. On the official endpoints, 56 overestimates contributed 189.55 of 337.15 NASA penalty points. A small average bias can hide consequential individual errors. The largest late error was 35.95 cycles on engine 15. [Evaluation and uncertainty](../reports/fd001/README.md)

The local promotion rule was written after development results were known. It requires verified replay, positive R² and improvements over the baseline in RMSE, MAE and NASA cost. Eligible candidates rank by validation RMSE, then MAE and cost. The official outcomes are now known. A future confirmatory study needs an independent holdout.

## Failure modes and monitoring

| Risk | Evidence or consequence | Review action |
| --- | --- | --- |
| Early life | The 125-cycle cap compresses long remaining lifetimes. | Compare raw and capped scores separately. |
| Sampling | Overlapping windows give longer runs more weight. | Inspect per-engine errors and bootstrap whole engines. |
| Sensor shift | Simulated bias raised validation RMSE from 24.48 to 38.99. | Inspect units, calibration and reference distributions. Match later outcomes to the pinned model. |
| Correlated channels | S11 ranks first by mean absolute TreeSHAP contribution. | Treat attribution as model behavior. It cannot establish physical cause. |
| Domain shift | Other operating regimes, fault modes and real fleets are untested. | Require new data, independent evaluation and domain review before extending scope. |

[Monitoring evidence](../reports/mlops/README.md) · [Attribution audit](../reports/explain/README.md) · [Rebuild instructions](QUALITY.md)

If a run cannot reproduce its schema or preprocessing, stop using that version. Check the dataset and artifact hashes, restore the matching registry and scaler, then verify predictions against saved validation rows. For investigation, request a known prior version explicitly. The previous alias only exists after a replacement.
