# FactoryPulse dashboard

Start [the API](../docs/API.md) and its local dependencies first. The dashboard uses the Vite proxy to reach FastAPI at 127.0.0.1:8001. It requires the seeded FD001 snapshot and registered models.

From this directory with Node 22.14 or compatible, run

```powershell
npm.cmd ci
npm.cmd run dev
```

Open [FactoryPulse](http://127.0.0.1:5174). Vite binds to loopback only. The locked install was generated with npm 11.21.3. If npm 11.3 reports an edgesOut resolver error use `npx.cmd --yes npm@11.21.3 ci`.

## Historical replay

The simulation opens at cycle 149. The range starts at 30 because inference requires 30 cycles. The end comes from the longest validation history. Play, pause, reset, step or drag the cycle slider. The 1× target is one cycle per second. The player waits for API snapshots when the network is slower. Engines that run out of history retain their last estimate and show the actual last cycle. Changing sections pauses playback.

- Fleet Overview sorts remaining life by estimate or ID. Click a bar or engine row to inspect it. Filters apply to the CSV export.
- Engine Diagnostics shows settings, the current estimate and raw channels. Sensor Explorer compares two channels on independent axes. Use the chart slider to zoom. Only readings up to the displayed endpoint are plotted.
- RUL Predictions calls the versioned model directly. Batch requests include engines still observed at that exact cycle.
- Model Performance compares saved evaluation results. Choose validation or official endpoints and raw or capped labels. Each population has a different number of observations.
- Explainable AI displays cached tree explanations for the selected endpoint and global validation importance. Values are associations in predicted cycles.
- MLOps Monitoring compares saved validation and simulated bias reports against the training reference. These and the evaluation tables are fixed snapshots, independent of playback.
- Maintenance Planning displays the API's illustrative alerts. Notes and optional review dates stay in this browser's local storage. Saving the same engine, cycle and date replaces that note. Removing a note has no effect on the underlying alert. No work orders or notifications are sent.

## Verification

```powershell
npm.cmd test
npm.cmd run build
npm.cmd run e2e
```

The Playwright tests launch a temporary preview of the production build on port 4174 and use installed Chrome in headless mode. The local API must be running. Test screenshots go under the project's ignored artifacts directory. The outage test intercepts the registry response in its isolated browser context only.
