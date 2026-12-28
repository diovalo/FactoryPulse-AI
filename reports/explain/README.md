# FD001 model explanations

All results use the 20 validation engines and frozen MLflow versions referenced in the [registry comparison](../mlops/comparison.csv). Each model explains the same 3,272 predictions, starting at cycle 30. The pipeline checks the registered run, scaler, input hashes, endpoint order and exact prediction replay from raw sensor histories. No test observations are needed.

## Findings

Sensor 11 ranked first across validation windows with a mean absolute contribution of 7.55 cycles for XGBoost and 10.69 for Random Forest. Sensor 4 followed at 6.52 and 10.24. At the individual feature level, the trailing ten-cycle mean of sensor 4 ranked first in both models.

At engine 3, cycle 149, XGBoost predicted 37.94 cycles and Random Forest predicted 37.86. Both exceeded the observed 30 cycles. Sensor 9 lowered the estimates by 23.65 and 26.65 cycles relative to their model baselines, the largest local contributions.

From 100 cycles remaining to failure, the average sensor 11 reading rose from −0.26 to +2.31 training standard deviations. Its average contribution changed from +4.79 to −17.26 cycles for XGBoost and +7.35 to −24.39 for Random Forest. Sensor 9 followed a different pattern, with its strongest negative contributions before the final cycle.

## How to read the charts

![Feature and sensor importance](importance.png)

TreeSHAP uses tree-path-dependent background statistics from the fitted trees. For each endpoint, the model's expected output plus the 70 signed contributions reconstructs the predicted remaining life in cycles. Positive contributions increase the estimate relative to the reference. The reference is model-specific. Both models learned targets capped at 125 cycles. Predictions are explained before any clipping.

[Feature importance](features.csv) averages absolute feature contributions over windows. The chart selects features by the larger importance across the models. [Sensor importance](sensors.csv) first sums the signed contributions of each sensor's current reading, rolling mean, rolling standard deviation, slope and change from the first cycle. Opposing effects can cancel. These sums explain the original model and do not estimate the effect of removing a sensor. Longer histories contribute more windows. [Per-engine importance](engine_importance.csv) supports equal-engine comparisons.

![Individual prediction](individual.png)

The example takes the lowest validation engine ID at 30 actual cycles remaining. This retrospective rule uses the label only to select the illustration. The [prediction summary](individual.json), [signed sensor effects](individual.csv) and [all feature effects](individual_features.csv) are available separately.

![Degradation trends](degradation.png)

The [trajectory table](trends.csv) aligns readings by known time to failure after inference. Each point uses exactly one observation from each of the 20 engines. Time runs toward failure from left to right. The four panels use the highest average sensor importances across both models. Solid curves use the left axis in predicted cycles. The dashed curve uses the right axis in training standard deviations. The models never receive the true remaining life as an input.

Correlated sensors and derived features can share attribution differently across models. A high contribution describes a predictive association. It cannot identify a failed component, establish causality or justify a real maintenance decision.

## Reproduce

From the repository root with the Phase 2–5 snapshots and local MLflow running, use the project environment.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m factorypulse.explain
& $python -m pytest -q tests/test_explain.py
```

The [audit record](audit.json) contains model identities, SHAP version, maximum reconstruction errors and hashes of the local arrays. The pipeline rejects errors above 0.001 cycles. The tests independently replay one endpoint per engine from the local Phase 3 models.

Full signed arrays stay under `artifacts/explain`. To render any cached validation endpoint, supply an engine and cycle, for example `python -m factorypulse.explain_report --case 3 149`. The output includes a plot, summary and both levels of attribution. Run without arguments to regenerate the standard report from cache.
