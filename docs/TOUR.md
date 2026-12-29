# Follow one engine through FactoryPulse

![Recorded dashboard tour showing fleet selection, historical replay and analysis](media/tour.gif)

This 26-second recording samples the local dashboard. It starts at cycle 149, follows ENG-003 through 4× replay and pauses at cycle 168. The timeline is simulated. Values come from the reference registry and validation histories. Open any screenshot at full size to inspect the controls.

## 1 · Find an engine

At cycle 149 the fleet contains 20 engines. Three fall in the critical band. Select ENG-003 in the table to inspect a warning with 37.9 estimated cycles remaining.

[![Fleet overview with estimated life by engine](media/fleet.png)](media/fleet.png)

## 2 · Check the operating context

Inspect the selected engine's sensor history and settings. The estimate belongs to this engine and replay cycle.

[![ENG-003 operating settings and sensor 11 at cycle 149](media/engine.png)](media/engine.png)

## 3 · Advance the history

Leave S11 selected and add S04 in Sensor Explorer. Each trace uses its own vertical scale. Set the speed to 4×, press Play and pause at 168. Use the step controls to correct an overshoot. The small channel plots follow the same time window and replay cutoff.

[![Sensor Explorer comparing S11 and S04 alongside 21 channel histories](media/sensors.png)](media/sensors.png)

## 4 · Pin the prediction

The XGBoost v4 estimate is now 15.71 cycles. Choose another registered version to compare estimates on the same history. The batch action evaluates the available fleet.

[![Versioned inference at cycle 168](media/prediction.png)](media/prediction.png)

## 5 · Compare the candidates

Choose official test, uncapped RUL and RMSE. The two tree models are close. Switch to validation and MAE to see why a different selection rule could change the winner.

[![Five candidate models on official endpoints](media/performance.png)](media/performance.png)

## 6 · Explain this estimate

The left chart ranks average absolute contributions across validation. The right chart shows signed contributions for ENG-003. Orange bars pull this prediction below the model baseline.

[![Global and local XGBoost sensor contributions](media/shap.png)](media/shap.png)

## 7 · Challenge the model

Inspect validation replay first. Then select the simulated sensor bias scenario. Compare the prediction distance with the measured error change in the [monitoring report](../reports/mlops/README.md).

[![Registry and drift scores for unchanged validation](media/monitoring.png)](media/monitoring.png)

## 8 · Review simulated alerts

The planning view marks engines whose histories have ended. Review notes live in this browser. They do not create external work orders.

[![Simulated review queue and browser-local notes](media/planning.png)](media/planning.png)

## Fleet layout comparison

| Earlier layout | Current layout |
| --- | --- |
| [![Earlier fleet with four separate summary cards](media/fleet-before.png)](media/fleet-before.png) | [![Current fleet with a shared condition strip and visible table rows](media/fleet.png)](media/fleet.png) |

Both views show the same replay cycle. The compact layout brings the first engine row into view on a 1280 × 800 display. At phone widths the table reorganizes into labeled rows. [Browser regression tests](../frontend/e2e/workstation.spec.ts) check the desktop view, replay cutoff and mobile model ranking.

[Return to the project](../README.md)
