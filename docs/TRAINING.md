# FD001 candidate training

The [five-seed LSTM study](../reports/lstm-seeds/README.md) repeats the original architecture and training schedule with different initial weights and minibatch orders. It runs separately from the benchmark and registry.

The run uses seed 42 and 14,459 aligned endpoints from 80 development engines. Each model targets min(remaining cycles, 125). All windows have equal weight, so longer trajectories contribute more. No model receives engine ID, cycle, trajectory length or target fields as features. Validation uses 3,272 windows from the other 20 engines. No validation labels drive fitting, stopping or parameter choice. The official files are excluded from the input list.

Training checks Phase 2 output hashes, reconstructs the scaler from training cycles, verifies both matrices against causal features, reconstructs targets and checks engine disjointness. A changed input fails before fitting. The local Phase 2 manifest is the trusted reference.

| File | Fit |
| --- | --- |
| naive.joblib | Constant mean of capped training labels, 81.4812 cycles |
| linear.joblib | Ordinary least squares on 70 standardized features |
| forest.joblib | 100 trees, minimum leaf size 4, feature fraction 0.7 |
| xgboost.ubj | 200 histogram trees, squared error, depth 5, learning rate 0.05 |
| lstm.pt | One 64-unit LSTM over 30 × 14 standardized measurements with a linear output |

The LSTM minimizes MSE on targets divided by 125. It uses Adam at 0.002, gradient norm clipping at 1, batches of 128 and 15 fixed epochs. The first local CUDA run's normalized training MSE went from 0.050452 to 0.006235. This measures optimization on training batches only.

## Replay and use

After [data verification](FD001.md), run these commands from the repository root in the native Windows environment.

```powershell
.\.venv\Scripts\python.exe -m factorypulse.training --device cpu
.\.venv\Scripts\python.exe -m pytest -q tests/test_training.py
```

Omit the device argument to select CUDA automatically when available. The trainer protects existing runs. Use `--out artifacts/replay` for an independent run. The tests and [evaluation](../reports/fd001/README.md) use the default directory.

Both fits produced exactly equal validation predictions for all candidates in the local environment. A fresh Python process checked hashes and reproduced the saved predictions from disk. Exact results across hardware, library versions or CPU versus CUDA are not guaranteed. The saved files are the first fit. Replay uses temporary storage.

The ignored local directory `artifacts/fd001-v1` contains the models, scaler with feature order, validation predictions in cycles, and a manifest recording hashes, package versions, settings, durations and LSTM loss history. Predictions are unbounded, with no clipping after inference. Validation rows overlap and must not be interpreted as independent engines. Benchmark scoring and model selection remain separate work.

Use `factorypulse.training.restore(path)` on trusted local artifacts only. Joblib can execute code when loading. Use `predict(model, batch)` for standardized inputs in the recorded order. The LSTM restores on CPU and the helper converts the output to cycles. Retain the matching preprocessing, cap and window configuration alongside each checkpoint.
