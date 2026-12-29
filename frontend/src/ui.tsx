import { useState, type ReactNode } from "react";
import { ChevronRight, Download, Search, Fan, RefreshCw } from "lucide-react";
import { id, fmt, filterFleet, type Engine, type Ctx } from "./data";
export function Panel({
  title,
  extra,
  children,
  sub,
}: {
  title: string;
  extra?: ReactNode;
  children: ReactNode;
  sub?: string;
}) {
  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <h2>{title}</h2>
          {sub && <p>{sub}</p>}
        </div>
        {extra}
      </div>
      {children}
    </section>
  );
}
export function State({
  error,
  retry,
}: {
  error?: Error | null;
  retry?: () => unknown;
}) {
  return (
    <div className="state" role="status">
      {error ? (
        <>
          {error.message}
          <button onClick={() => (retry ? retry() : location.reload())}>
            <RefreshCw />
            Retry
          </button>
        </>
      ) : (
        "Loading data…"
      )}
    </div>
  );
}
export const Badge = ({ status }: { status: string }) => (
  <span className={"badge " + status}>{status}</span>
);
export function Asset({ ctx }: { ctx: Ctx }) {
  return (
    <select
      aria-label="Select engine"
      value={ctx.asset.engine}
      onChange={(e) => ctx.choose(+e.target.value)}
    >
      {ctx.fleet.map((r) => (
        <option key={r.engine} value={r.engine}>
          {id(r.engine)}
        </option>
      ))}
    </select>
  );
}
export function download(rows: Engine[]) {
  const blob = new Blob(
    [
      [
        "engine,cycle,version,prediction,status",
        ...rows.map((r) =>
          [r.engine, r.cycle, r.version, r.prediction, r.status].join(","),
        ),
      ].join("\n"),
    ],
    { type: "text/csv" },
  );
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "fd001-fleet.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
export function Table({
  ctx,
  rows = ctx.fleet,
  title = "Engine fleet",
}: {
  ctx: Ctx;
  rows?: Engine[];
  title?: string;
}) {
  const [term, search] = useState(""),
    [status, filter] = useState(""),
    [sort, order] = useState(title === "Maintenance alerts" ? "low" : "id");
  const list = filterFleet(rows, term, status).sort((a, b) =>
    sort === "id"
      ? a.engine - b.engine
      : sort === "low"
        ? a.prediction - b.prediction
        : b.prediction - a.prediction,
  );
  return (
    <Panel
      title={title}
      extra={
        <div className="tools">
          <label className="search">
            <Search />
            <input
              placeholder="Search engines"
              aria-label="Search engines"
              value={term}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <select
            aria-label="Filter by status"
            value={status}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">All statuses</option>
            {["normal", "warning", "critical"].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <select
            value={sort}
            aria-label="Sort fleet"
            onChange={(e) => order(e.target.value)}
          >
            <option value="id">Engine ID</option>
            <option value="low">Lowest RUL</option>
            <option value="high">Highest RUL</option>
          </select>
          <button
            title="Export filtered CSV"
            aria-label="Export filtered CSV"
            onClick={() => download(list)}
          >
            <Download />
          </button>
        </div>
      }
    >
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Engine ID",
                "Status",
                "Cycle",
                "Predicted RUL",
                "Model",
                "",
              ].map((s) => (
                <th key={s}>{s}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.map((r) => (
              <tr
                key={r.engine}
                className="jump"
                onClick={() => ctx.open(r.engine)}
              >
                <td data-label="Engine ID">
                  <button className="textbtn">
                    <Fan />
                    {id(r.engine)}
                  </button>
                </td>
                <td data-label="Status">
                  <Badge status={r.status} />
                </td>
                <td data-label="Cycle">
                  {r.cycle}
                  {r.cycle < ctx.cycle ? " (ended)" : ""}
                </td>
                <td data-label="Predicted RUL">
                  <div className="rul">
                    <strong>{fmt(r.prediction)}</strong> cycles{" "}
                    <div className={"track " + r.status}>
                      <i
                        style={{
                          width:
                            Math.min(
                              100,
                              Math.max(0, (r.prediction / 125) * 100),
                            ) + "%",
                        }}
                      />
                    </div>
                  </div>
                </td>
                <td data-label="Model">v{r.version}</td>
                <td data-label="">
                  <ChevronRight />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!list.length && <p className="state">No engines match these filters.</p>}
    </Panel>
  );
}
