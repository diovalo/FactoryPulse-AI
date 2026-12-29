# Interview guide · FactoryPulse AI

## A 30-second introduction

“I built a simulator that estimates remaining engine life from historical sensors. I held out entire engines, trained five models and compared them on NASA’s official FD001 endpoints. XGBoost achieved 14.36 cycles RMSE, but the difference from Random Forest was small. The engineering challenge was reproducing each estimate from raw history, tracking its model version and explaining how sensor changes affected the result.”

## Three-minute walkthrough

| Time | Show | Point to make |
| --- | --- | --- |
| 0–40 s | [Fleet and ENG-003](TOUR.md) | Historical replay changes the available input. No future measurements enter a prediction. |
| 40–90 s | [Performance](../reports/fd001/README.md) | Compare the mean baseline with both trees. Explain the confidence interval and the cost of late warnings. |
| 90–130 s | [SHAP](../reports/explain/README.md) | Contrast a global ranking with the signed contributions to one prediction. |
| 130–180 s | [Monitoring](../reports/mlops/README.md) | Switch to simulated bias, explain delayed labels and identify the pinned registry version. |

## Technical follow-ups

**Why split by engine?** Adjacent 30-cycle windows share 29 observations. A random window split could place almost identical histories on both sides. Splitting engine IDs first also keeps validation statistics out of preprocessing.

**Why compare a sequence model with engineered features?** The LSTM learns from 30 ordered readings per channel. Trees receive explicit rolling statistics and change since the first cycle. They share endpoints, but their information summaries differ. This experiment cannot isolate architecture as the sole reason for the ranking.

**Why does test RMSE look lower?** Validation weights every eligible endpoint. The official protocol gives each truncated trajectory one vote. The distributions of remaining life differ, and the training cap can penalize long-life endpoints under raw scoring.

**Would you always promote XGBoost?** No. It won the recorded RMSE policy. The paired interval includes zero, and LSTM had slightly better validation MAE. I would specify costs and acceptance criteria before collecting a new test set.

**How do you detect drift without labels?** Compare feature and prediction distributions with the frozen reference. A shift warrants investigation. Performance loss requires matched outcomes. The bias experiment can measure both because it preserves known labels.

**What did Docker verification catch?** Windows checkout line endings affected formatting. A root-owned cache also blocked a dependency check under the unprivileged container account. Git attributes and a separate runtime home fixed those issues. Repeating startup tested persisted data and registry reuse.

**What would real deployment require?** Authenticated access, protected transport, managed secrets, data contracts for missing and delayed measurements, external validation across operating regimes, monitored rollback and an independently reviewed safety process. The current system runs locally.

## CV wording

Built a reproducible NASA FD001 predictive-maintenance simulator with PyTorch, XGBoost, MLflow, FastAPI, PostgreSQL and React. Compared five models on 100 official endpoints and integrated versioned inference, TreeSHAP explanations and simulated sensor drift.

[Project overview](../README.md)
