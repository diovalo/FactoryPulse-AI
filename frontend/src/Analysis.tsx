import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Panel, Table, Asset, State, Badge } from "./ui";
import { Bars } from "./charts";
import { names, fmt, id, useApi, request, type Ctx, type Engine } from "./data";
type Values = Record<string, number>;
type Scores = {
  model: string;
  version: number;
  metrics: {
    timing: Values;
    scores: {
      target: string;
      split: string;
      rmse: number;
      mae: number;
      nasa: number;
      r2: number;
      n: number;
    }[];
  };
};
export function Performance() {
  const q = useApi<Scores[]>("/models/metrics");
  const [split, set] = useState("official"),
    [target, change] = useState("raw"),
    [metric, measure] = useState<"rmse" | "mae" | "nasa" | "r2">("rmse");
  if (!q.data) return <State error={q.error} retry={q.refetch} />;
  const entries = q.data.map((m) => ({
    ...m.metrics.scores.find((s) => s.split === split && s.target === target)!,
    name: names[m.model],
    ...m.metrics.timing,
    t: m.metrics.timing,
  }));
  const best = entries.reduce((a, b) =>
    (metric === "r2" ? b[metric] > a[metric] : b[metric] < a[metric]) ? b : a,
  );
  return (
    <>
      <Panel
        title="Model comparison"
        sub={
          split === "official"
            ? "One final window per official test engine"
            : "Overlapping windows from 20 validation engines"
        }
        extra={
          <div className="tools">
            <select
              aria-label="Evaluation split"
              value={split}
              onChange={(e) => set(e.target.value)}
            >
              <option value="official">Official test</option>
              <option value="validation">Validation</option>
            </select>
            <select
              aria-label="Target policy"
              value={target}
              onChange={(e) => change(e.target.value)}
            >
              <option value="raw">Uncapped RUL</option>
              <option value="capped125">Capped at 125</option>
            </select>
            <select
              aria-label="Metric"
              value={metric}
              onChange={(e) => measure(e.target.value as typeof metric)}
            >
              {["rmse", "mae", "nasa", "r2"].map((k) => (
                <option key={k} value={k}>
                  {k.toUpperCase()}
                </option>
              ))}
            </select>
          </div>
        }
      >
        <Bars
          data={Object.fromEntries(entries.map((r) => [r.name, r[metric]]))}
          label={metric.toUpperCase()}
          decimals={3}
        />
        <p className="note">
          <strong>
            {best.name} leads on {metric === "r2" ? "R²" : metric.toUpperCase()}
            .{" "}
          </strong>
          {entries[0]?.n} observations.{" "}
          {metric === "r2" ? "Higher is better" : "Lower is better"} / NASA
          penalizes late warnings more heavily.
        </p>
      </Panel>
      <Panel title="Evaluation results">
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Model",
                  "RMSE",
                  "MAE",
                  "R²",
                  "NASA",
                  "Fit (s)",
                  "CPU p95 (ms)",
                ].map((n) => (
                  <th key={n}>{n}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {entries.map((r) => (
                <tr key={r.name} className={r === best ? "leader" : undefined}>
                  <td data-label="Model">{r.name}</td>
                  {[r.rmse, r.mae, r.r2, r.nasa, r.t.fit_s, r.t.p95_ms].map(
                    (v, i) => (
                      <td
                        data-label={
                          [
                            "RMSE",
                            "MAE",
                            "R²",
                            "NASA",
                            "Fit (s)",
                            "CPU p95 (ms)",
                          ][i]
                        }
                        key={i}
                        className={
                          ["rmse", "mae", "r2", "nasa"][i] === metric
                            ? "measure"
                            : undefined
                        }
                      >
                        {fmt(v, 3)}
                      </td>
                    ),
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}
type Attr = { sensors: Values; features: Values; base: number };
export function Explain({ ctx }: { ctx: Ctx }) {
  const [mode, set] = useState<"features" | "sensors">("sensors");
  const trees = ctx.registry.versions.filter((v) =>
    ["xgboost", "forest"].includes(v.model),
  );
  const [v, pick] = useState(
    trees.find((v) => v.version === ctx.registry.champion)?.version ??
      trees[0]?.version,
  );
  const a = ctx.asset;
  const g = useApi<{ importance: Attr }>("/explanations/global?version=" + v);
  const l = useApi<{ explanation: Attr; prediction: number; cycle: number }>(
    "/engines/" + a.engine + "/explanation?cycle=" + a.cycle + "&version=" + v,
  );
  const local = l.data;
  return (
    <>
      <div className="headline">
        <Asset ctx={ctx} />
        <select
          aria-label="Tree model"
          value={v}
          onChange={(e) => pick(+e.target.value)}
        >
          {trees.map((m) => (
            <option key={m.version} value={m.version}>
              {names[m.model]} v{m.version}
            </option>
          ))}
        </select>
        <select
          value={mode}
          aria-label="Attribution grouping"
          onChange={(e) => set(e.target.value as typeof mode)}
        >
          <option value="sensors">Sensors</option>
          <option value="features">Top features</option>
        </select>
      </div>
      {g.error ||
      l.error ||
      !local ||
      !g.data ||
      g.isPlaceholderData ||
      l.isPlaceholderData ? (
        <State error={g.error || l.error} />
      ) : (
        <div className="pair">
          <Panel
            title="Global importance"
            sub="Mean absolute SHAP across validation cycles"
          >
            <Bars label="Mean |SHAP|" data={g.data.importance[mode]} />
          </Panel>
          <Panel
            title={id(a.engine) + " / Cycle " + local.cycle}
            sub={
              "Baseline " +
              fmt(local.explanation.base) +
              " → prediction " +
              fmt(local.prediction) +
              " cycles"
            }
          >
            <Bars signed label="Signed SHAP" data={local.explanation[mode]} />
          </Panel>
        </div>
      )}
      <p>
        SHAP describes predictive associations. Orange reduces the estimate and
        teal increases it. These contributions do not identify physical causes.
      </p>
    </>
  );
}
type Drift = {
  scenario: string;
  version: string;
  observed_rmse: number;
  labeled: number;
  prediction_alert: boolean;
  distances: Values;
  flagged_sensors: string[];
};
export function Monitoring({ ctx }: { ctx: Ctx }) {
  const q = useApi<Drift[]>("/monitoring/drift");
  const [scenario, set] = useState("validation");
  const d = q.data?.find((r) => r.scenario === scenario);
  if (!q.data) return <State error={q.error} retry={q.refetch} />;
  if (!d) return <p>No monitoring snapshot available.</p>;
  return (
    <>
      <div className="headline">
        <select
          value={scenario}
          aria-label="Drift scenario"
          onChange={(e) => set(e.target.value)}
        >
          <option value="validation">Validation replay</option>
          <option value="simulated_sensor_bias">Simulated sensor bias</option>
        </select>
        <strong>
          v{d.version} / {d.labeled} labeled windows
        </strong>
        <span>RMSE {fmt(d.observed_rmse, 2)}</span>
        <span>Prediction distance {fmt(d.distances.prediction, 3)}</span>
        <Badge status={d.prediction_alert ? "warning" : "normal"} />
      </div>
      <div className="pair">
        <Panel
          title="Sensor drift"
          sub={
            "Threshold 0.20, flagged sensors " + d.flagged_sensors.join(", ")
          }
        >
          <Bars
            label="Normalized Wasserstein distance"
            decimals={3}
            threshold={0.2}
            data={Object.fromEntries(
              Object.entries(d.distances).filter(([k]) => k !== "prediction"),
            )}
          />
        </Panel>
        <Panel title="Model registry" sub={ctx.registry.registry}>
          {ctx.registry.versions.map((v) => (
            <div className="line" key={v.version}>
              <strong>{names[v.model]}</strong>
              <span>v{v.version}</span>
              {v.version === ctx.registry.champion && (
                <Badge status="champion" />
              )}
            </div>
          ))}
          <p className="note">
            Snapshot distances compare validation windows with training data.
            Drift flags are prompts for review.
          </p>
          <a
            className="note"
            href="http://127.0.0.1:5001"
            target="_blank"
            rel="noreferrer"
          >
            Open MLflow
          </a>
        </Panel>
      </div>
    </>
  );
}
export function Predictions({ ctx }: { ctx: Ctx }) {
  const { asset: a } = ctx;
  const [version, set] = useState(ctx.version);
  const q = useApi<Engine>(
    "/engines/" +
      a.engine +
      "/prediction?version=" +
      version +
      "&cycle=" +
      a.cycle,
  );
  const batch = useMutation({
    mutationFn: ({
      cycle,
      version,
      engines,
    }: {
      cycle: number;
      version: number;
      engines: number[];
    }) =>
      request<Engine[]>("/predictions/batch", undefined, {
        cycle,
        version,
        engines,
      }),
  });
  const active = ctx.fleet.filter((r) => r.cycle === ctx.cycle);
  return (
    <>
      <Panel
        title="Versioned inference"
        sub="Live inference from historical readings"
        extra={
          <div className="tools">
            <Asset ctx={ctx} />
            <select
              aria-label="Inference model"
              value={version}
              onChange={(e) => {
                set(+e.target.value);
                batch.reset();
              }}
            >
              {ctx.registry.versions.map((m) => (
                <option key={m.version} value={m.version}>
                  {names[m.model]} v{m.version}
                </option>
              ))}
            </select>
          </div>
        }
      >
        {q.error || !q.data || q.isPlaceholderData ? (
          <State error={q.error} />
        ) : (
          <div className="forecast">
            <div>
              <strong>{fmt(q.data.prediction, 2)}</strong> cycles remaining
            </div>
            <div className="scale" aria-label="Estimate on a 125 cycle scale">
              <i
                style={{
                  width:
                    Math.max(
                      0,
                      Math.min(100, (q.data.prediction / 125) * 100),
                    ) + "%",
                }}
              />
            </div>
            <div className="ticks">
              <span>0</span>
              <span>125 cycles</span>
            </div>
            <span>
              {id(a.engine)} at cycle {q.data.cycle}
            </span>
            <span>Champion estimate {fmt(a.prediction, 2)}</span>
            <span>
              Difference {fmt(q.data.prediction - a.prediction, 2)} cycles
            </span>
          </div>
        )}
      </Panel>
      <Panel
        title="Batch predictions"
        sub="Includes engines with readings at the selected cycle"
        extra={
          <button
            className="primary"
            disabled={!active.length || batch.isPending}
            onClick={() =>
              batch.mutate({
                cycle: ctx.cycle,
                version,
                engines: active.map((r) => r.engine),
              })
            }
          >
            {batch.isPending ? "Running…" : "Run batch / " + active.length}
          </button>
        }
      >
        {batch.error ? (
          <State error={batch.error} retry={batch.reset} />
        ) : batch.data ? (
          <>
            <p className="note">
              Completed at cycle {batch.data[0]?.cycle} / v
              {batch.data[0]?.version}
            </p>
            <div className="channels">
              {batch.data.map((r) => (
                <button key={r.engine} onClick={() => ctx.open(r.engine)}>
                  {id(r.engine)}
                  <strong>{fmt(r.prediction)} cycles</strong>
                </button>
              ))}
            </div>
          </>
        ) : (
          <div className="note">
            <p>
              Run the selected model to compare estimates across active engines.
            </p>
            <div className="roster">
              {active.map((r) => (
                <span key={r.engine}>{id(r.engine)}</span>
              ))}
            </div>
          </div>
        )}
      </Panel>
    </>
  );
}
export function Maintenance({ ctx }: { ctx: Ctx }) {
  const q = useApi<Engine[]>(
    "/maintenance/alerts?cycle=" + ctx.cycle + "&version=" + ctx.version,
  );
  const key = "factorypulse:plans:v1";
  const [plans, set] = useState<Record<string, string>>(() => {
    try {
      return JSON.parse(localStorage.getItem(key) || "{}");
    } catch {
      return {};
    }
  });
  const [due, schedule] = useState("");
  const [text, edit] = useState(""),
    [error, fail] = useState(false);
  function save(k: string, v: string) {
    const next = { ...plans };
    if (v) next[k] = v;
    else delete next[k];
    try {
      localStorage.setItem(key, JSON.stringify(next));
      set(next);
      edit("");
      fail(false);
    } catch {
      fail(true);
    }
  }
  return (
    <>
      <Panel
        title="Review plan"
        sub="Simulation notes saved only in this browser"
      >
        <form
          className="headline"
          onSubmit={(e) => {
            e.preventDefault();
            save(
              id(ctx.asset.engine) +
                " · Cycle " +
                ctx.asset.cycle +
                (due ? " · Review " + due : ""),
              text.trim(),
            );
            schedule("");
          }}
        >
          <Asset ctx={ctx} />
          <input
            aria-label="Review note"
            required
            placeholder="Add a review note"
            value={text}
            maxLength={200}
            onChange={(e) => edit(e.target.value)}
          />
          <label>
            Review date{" "}
            <input
              type="date"
              value={due}
              onChange={(e) => schedule(e.target.value)}
            />
          </label>
          <button className="primary" disabled={!text.trim()}>
            Save note
          </button>
        </form>
        {error && <p>Browser storage unavailable.</p>}
        {Object.entries(plans).map(([k, v]) => (
          <div key={k} className="line">
            <strong>{k.replaceAll(" · ", " / ")}</strong>
            <span>{v}</span>
            <button onClick={() => save(k, "")}>Remove</button>
          </div>
        ))}
      </Panel>
      {q.data && !q.isPlaceholderData ? (
        <Table ctx={ctx} rows={q.data} title="Maintenance alerts" />
      ) : (
        <State error={q.error} />
      )}
      <p>
        Critical ≤ 15 cycles / Warning above 15 through 40 cycles. Illustrative
        planning thresholds only.
      </p>
    </>
  );
}
