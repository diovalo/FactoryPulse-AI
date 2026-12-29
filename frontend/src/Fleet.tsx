import { useState } from "react";
import {
  ArrowRight,
  Fan,
  Timer,
  TriangleAlert,
  OctagonAlert,
  ChevronRight,
} from "lucide-react";
import { Panel, Table, Badge, Asset, State } from "./ui";
import { Chart, x, y, teal } from "./charts";
import { color, fmt, id, sensor, useApi, type Ctx, type History } from "./data";
export function Fleet({ ctx }: { ctx: Ctx }) {
  const { fleet } = ctx;
  const [sort, set] = useState("rul");
  const sorted = [...fleet].sort((a, b) => a.prediction - b.prediction);
  const data = sort === "rul" ? [...sorted].reverse() : fleet;
  const count = (s: string) => fleet.filter((r) => r.status === s).length;
  const alerts = sorted.filter((r) => r.status !== "normal");
  const stats = [
    {
      title: "Total engines",
      value: fleet.length,
      info: count("normal") + " normal",
      icon: Fan,
      c: "#83afff",
    },
    {
      title: "Average RUL",
      value: fmt(fleet.reduce((s, r) => s + r.prediction, 0) / fleet.length),
      info: "Remaining cycles",
      icon: Timer,
      c: teal,
    },
    {
      title: "Warning",
      value: count("warning"),
      info: "> 15 to 40 cycles",
      icon: TriangleAlert,
      c: color.warning,
    },
    {
      title: "Critical",
      value: count("critical"),
      info: "≤ 15 cycles",
      icon: OctagonAlert,
      c: color.critical,
    },
  ];
  return (
    <>
      <div className="stats">
        {stats.map((s) => (
          <section className="stat" key={s.title}>
            <span>{s.title}</span>
            <div style={{ color: s.c, background: s.c + "16" }}>
              <s.icon />
            </div>
            <b>{s.value}</b>
            <small>{s.info}</small>
          </section>
        ))}
      </div>
      <div className="overview">
        <Panel
          title="Remaining useful life"
          sub="Predicted cycles by engine"
          extra={
            <select
              aria-label="Order chart"
              value={sort}
              onChange={(e) => set(e.target.value)}
            >
              <option value="rul">Highest RUL</option>
              <option value="id">Engine ID</option>
            </select>
          }
        >
          <Chart
            label="Remaining useful life by engine"
            click={(i) => ctx.open(data[i].engine)}
            height={222}
            option={{
              xAxis: x(data.map((r) => String(r.engine).padStart(3, "0"))),
              yAxis: y,
              grid: { left: 42, right: 18, bottom: 29, top: 15 },
              series: [
                {
                  name: "RUL (cycles)",
                  type: "bar",
                  barWidth: "62%",
                  barMaxWidth: 30,
                  data: data.map((r) => ({
                    value: r.prediction,
                    itemStyle: {
                      color: color[r.status],
                      borderRadius: [3, 3, 0, 0],
                    },
                  })),
                },
              ],
            }}
          />
          <div className="legend">
            {(["normal", "warning", "critical"] as const).map((s) => (
              <span key={s}>
                <i style={{ background: color[s] }} />
                {s}
              </span>
            ))}
            <small>Engine ID</small>
          </div>
        </Panel>
        <Panel
          title="Priority alerts"
          extra={
            <a href="#maintenance">
              View all <ArrowRight />
            </a>
          }
        >
          {alerts.slice(0, 4).map((r) => (
            <button
              className="alertrow"
              key={r.engine}
              onClick={() => ctx.open(r.engine)}
            >
              <div className={"fan " + r.status}>
                <Fan />
              </div>
              <div>
                <strong>{id(r.engine)}</strong>
                <small>{fmt(r.prediction)} cycles left</small>
              </div>
              <Badge status={r.status} />
              <ChevronRight />
            </button>
          ))}
          {!alerts.length && <p className="state">No alerts at this cycle.</p>}
        </Panel>
      </div>
      <Table ctx={ctx} />
    </>
  );
}
export function Sensors({
  ctx,
  explore = false,
}: {
  ctx: Ctx;
  explore?: boolean;
}) {
  const { asset: a } = ctx;
  const q = useApi<History>("/engines/" + a.engine + "/sensors");
  const [selected, select] = useState(["s11"]),
    [span, change] = useState(60);
  if (!q.data) return <State error={q.error} retry={q.refetch} />;
  const history = q.data.history.filter((h) => h.cycle <= a.cycle);
  const rows = span ? history.slice(-span) : history;
  const last = history.at(-1);
  if (!last) return <div className="state">No readings in this interval.</div>;
  function toggle(k: string) {
    select((prev) =>
      prev.includes(k)
        ? prev.length > 1
          ? prev.filter((s) => s !== k)
          : prev
        : explore
          ? [...prev.slice(-1), k]
          : [k],
    );
  }
  return (
    <>
      <div className="headline">
        <Asset ctx={ctx} />
        <Badge status={a.status} />
        <span>
          Cycle {a.cycle}
          {a.cycle < ctx.cycle ? " · Replay ended" : ""}
        </span>
        <strong>{fmt(a.prediction)} cycles remaining</strong>
        <a href="#explain">
          Explain estimate <ArrowRight />
        </a>
      </div>
      <Panel
        title={explore ? "Compare sensor signals" : "Sensor history"}
        sub={
          explore
            ? "Select up to two channels below. Each has its own vertical scale."
            : "Select a channel below to inspect its raw readings."
        }
        extra={
          <select
            value={span}
            onChange={(e) => change(+e.target.value)}
            aria-label="Time window"
          >
            {[30, 60, 120, 0].map((n) => (
              <option key={n} value={n}>
                {n ? "Last " + n + " cycles" : "All observed cycles"}
              </option>
            ))}
          </select>
        }
      >
        <Chart
          label="Sensor history"
          height={310}
          option={{
            grid: { top: 48, left: 76, right: 80, bottom: 63 },
            legend: { top: 2, textStyle: { color: "#c0d0e0" } },
            dataZoom: [
              { type: "inside" },
              {
                type: "slider",
                height: 16,
                bottom: 9,
                borderColor: "#394656",
                textStyle: { color: "#9aadc1" },
              },
            ],
            xAxis: x(rows.map((h) => String(h.cycle))),
            yAxis: selected.map(() => ({ ...y, scale: true })),
            series: selected.map((k, i) => ({
              name: k.toUpperCase(),
              type: "line",
              symbol: "none",
              yAxisIndex: i,
              data: rows.map((r) => r.readings[k]),
              areaStyle: i ? undefined : { opacity: 0.08 },
            })),
          }}
        />
      </Panel>
      <Panel
        title="Sensor channels"
        sub={"Observed values at cycle " + a.cycle}
      >
        <div className="channels">
          {Array.from({ length: 21 }, (_, i) => sensor(i + 1)).map((k) => (
            <button
              key={k}
              aria-pressed={selected.includes(k)}
              onClick={() => toggle(k)}
            >
              {k.toUpperCase()}
              <strong>{last.readings[k]}</strong>
            </button>
          ))}
        </div>
      </Panel>
      {!explore && (
        <Panel title="Operating settings">
          <div className="headline">
            {[1, 2, 3].map((n) => (
              <span key={n}>
                Setting {n} · {last.readings["setting" + n]}
              </span>
            ))}
          </div>
        </Panel>
      )}
    </>
  );
}
