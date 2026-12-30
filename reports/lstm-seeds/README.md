# FD001 LSTM sensitivity to training seed

Five independently initialized fits used the [original training settings](../../docs/TRAINING.md). The engine split stayed at seed 42. Each run reset PyTorch's generator for initialization and minibatch ordering, created a new optimizer and trained for 15 epochs on the same 14,459 examples. All models use fixed settings. No hyperparameter tuning was done.

## Uncapped remaining life

| Training seed | Validation RMSE | Official RMSE | Official MAE | Official R² | Official NASA sum |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 42 | 24.869 | 16.147 | 12.627 | 0.849 | 467.59 |
| 43 | 25.145 | 15.720 | 11.689 | 0.857 | 433.39 |
| 44 | 24.786 | 15.737 | 11.338 | 0.857 | 521.83 |
| 45 | 25.312 | 15.111 | 11.733 | 0.868 | 357.14 |
| 46 | 25.020 | 15.246 | 11.903 | 0.865 | 409.98 |

| Split | Metric | Mean | Sample SD | Minimum | Maximum |
| --- | --- | ---: | ---: | ---: | ---: |
| Validation | RMSE | 25.027 | 0.211 | 24.786 | 25.312 |
| Validation | MAE | 17.275 | 0.219 | 16.930 | 17.448 |
| Validation | R² | 0.7671 | 0.0039 | 0.7618 | 0.7716 |
| Validation | NASA sum | 131676.05 | 5354.32 | 126700.61 | 139325.25 |
| Official | RMSE | 15.592 | 0.417 | 15.111 | 16.147 |
| Official | MAE | 11.858 | 0.476 | 11.338 | 12.627 |
| Official | R² | 0.8591 | 0.0075 | 0.8490 | 0.8678 |
| Official | NASA sum | 437.98 | 61.74 | 357.14 | 521.83 |

RMSE and MAE are in cycles. Each fit contributes one score per metric. Sample SD uses four degrees of freedom. Validation covers 3,272 overlapping endpoints from 20 engines. The official test uses 100 final endpoints. NASA costs are sums, so compare them only within a split. See [per-fit scores](scores.csv) and [full statistics](summary.csv) for signed bias and the capped-label analysis.

The original seed 42 had the lowest validation MAE of the five fits and the highest official RMSE. Even the smallest observed LSTM test RMSE exceeded the [reference XGBoost result](../fd001/README.md) of 14.356. The range describes training randomness conditional on this split. It gives no confidence interval for performance on new engines.

The official labels were already known from the original evaluation. All five checkpoints were frozen before rescoring them. No seed was selected for deployment. The original benchmark, registry and champion remain unchanged.

## Reproduce

After generating the original FD001 training artifacts, run from the project root using the locked environment.

```powershell
.\.venv\Scripts\python.exe -m factorypulse.lstm_seeds --device cuda
```

The measured run used PyTorch 2.14.1+cu130 on an RTX 3050 laptop GPU. Use `--device cpu` on CPU-only machines. Results may differ across devices. The runner checks source inputs and verifies checkpoint reloads. It writes models, predictions, scores, summaries and a manifest to the ignored `artifacts/lstm-seeds` directory. Existing outputs are protected. Pass `--out artifacts/lstm-repeat` to repeat the run independently.
