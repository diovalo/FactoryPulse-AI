import { createRoot } from "react-dom/client";
import { useEffect, useState, useRef } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  Activity,
  LayoutDashboard,
  Fan,
  ChartNoAxesCombined,
  Timer,
  ChartColumn,
  Workflow,
  RadioTower,
  Wrench,
  Menu,
  X,
  ChevronRight,
  Bell,
  Play,
  Pause,
  RotateCcw,
  Database,
  PanelLeft,
  BookOpen,
  Rewind,
  FastForward,
  Boxes,
} from "lucide-react";
import { Registry, Engine, Ctx, advance, names, request, useApi } from "./data";
import { State } from "./ui";
import { Fleet, Sensors } from "./Fleet";
import {
  Performance,
  Predictions,
  Explain,
  Monitoring,
  Maintenance,
} from "./Analysis";
import "@fontsource-variable/inter";
import "@fontsource/ibm-plex-mono/500.css";
import "./style.css";

const pages = [
  ["fleet", "Fleet Overview", LayoutDashboard],
  ["diagnostics", "Engine Diagnostics", Fan],
  ["sensors", "Sensor Explorer", ChartNoAxesCombined],
  ["predictions", "RUL Predictions", Timer],
  ["performance", "Model Performance", ChartColumn],
  ["explain", "Explainable AI", Workflow],
  ["monitoring", "MLOps Monitoring", RadioTower],
  ["maintenance", "Maintenance Planning", Wrench],
] as const;
const current = () =>
  Math.max(
    0,
    pages.findIndex((p) => p[0] === location.hash.slice(1)),
  );
function App() {
  const [page, go] = useState(current),
    [menu, toggle] = useState(false),
    [compact, collapse] = useState(false);
  const lastStep = useRef(0);
  const [engine, choose] = useState(3),
    [cycle, seek] = useState(149),
    [play, run] = useState(false),
    [speed, rate] = useState(1);
  const ready = useQuery({
    queryKey: ["ready"],
    queryFn: () => request<{ champion: number }>("/ready"),
    retry: 1,
    refetchInterval: 30000,
  });
  const registry = useApi<Registry>("/models/versions");
  const version = ready.data?.champion ?? registry.data?.champion;
  const range = useApi<Engine[]>(
    "/engines?cycle=1000&version=" + version,
    !!version,
  );
  const end = Math.max(30, ...(range.data || []).map((e) => e.cycle));
  const q = useQuery({
    queryKey: ["fleet", cycle, version],
    enabled: !!version,
    queryFn: async ({ signal }) => ({
      rows: await request<Engine[]>(
        "/engines?cycle=" + cycle + "&version=" + version,
        signal,
      ),
      cycle,
    }),
    placeholderData: (last) => last,
    retry: 1,
    staleTime: 60000,
  });
  useEffect(() => {
    const update = () => {
      go(current());
      toggle(false);
      run(false);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  useEffect(() => {
    document.title = pages[page][1] + " · FactoryPulse AI";
  }, [page]);
  const err = registry.error || range.error || q.error;
  useEffect(() => {
    if (!play) return;
    if (cycle >= end || err) {
      run(false);
      return;
    }
    if (q.isFetching) return;
    const t = setTimeout(
      () => {
        lastStep.current = performance.now();
        seek(advance(cycle, end));
      },
      Math.max(0, 1000 / speed - (performance.now() - lastStep.current)),
    );
    return () => clearTimeout(t);
  }, [cycle, play, speed, end, q.isFetching, err]);
  const fleet = q.data?.rows || [];
  const asset = fleet.find((r) => r.engine === engine) ?? fleet[0];
  const ctx: Ctx = {
    fleet,
    asset,
    registry: registry.data!,
    cycle: q.data?.cycle ?? cycle,
    version: asset?.version,
    choose,
    open: (n) => {
      choose(n);
      location.hash = "diagnostics";
    },
  };
  const alerts = fleet.filter((r) => r.status !== "normal").length;
  const model = registry.data?.versions.find((v) => v.version === version);
  const replay = ![4, 6].includes(page);
  function jump(n: number) {
    run(false);
    seek(Math.min(end, Math.max(30, n)));
  }
  return (
    <div
      className={
        "shell " + (menu ? "opened " : "") + (compact ? "compact" : "")
      }
    >
      {menu && (
        <button
          className="shade"
          aria-label="Close menu"
          onClick={() => toggle(false)}
        />
      )}
      <aside>
        <div className="brand">
          <div className="logo">
            <Activity />
          </div>
          <b>
            FactoryPulse <em>AI</em>
          </b>
          <button
            className="mobile"
            onClick={() => toggle(false)}
            aria-label="Close navigation"
          >
            <X />
          </button>
        </div>
        <nav>
          {pages.map(([slug, name, Icon], i) => (
            <div key={slug}>
              {[0, 4, 7].includes(i) && (
                <h3>
                  {i === 0
                    ? "Operations"
                    : i === 4
                      ? "Intelligence"
                      : "Planning"}
                </h3>
              )}
              <a
                href={"#" + slug}
                onClick={() => toggle(false)}
                title={name}
                aria-current={page === i ? "page" : undefined}
              >
                <Icon />
                <span>{name}</span>
                {i === 7 && !!alerts && <b>{alerts}</b>}
              </a>
            </div>
          ))}
        </nav>
        <div className="sidefoot">
          <div>
            <Boxes />
            <span>
              Champion model
              <strong>
                {model
                  ? names[model.model] + " v" + model.version
                  : "Unavailable"}
              </strong>
            </span>
          </div>
          <a
            href="http://127.0.0.1:8001/docs"
            target="_blank"
            rel="noreferrer"
            title="API documentation"
          >
            <BookOpen />
            <span>API documentation</span>
          </a>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <button
            className="desktop"
            title="Toggle sidebar"
            onClick={() => collapse(!compact)}
          >
            <PanelLeft />
          </button>
          <button
            aria-label="Open navigation"
            className="mobile"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <span className="crumb">
            FD001 <ChevronRight />
          </span>
          <strong>{pages[page][1]}</strong>
          <div
            className={
              "connection " +
              (ready.isError ? "critical" : ready.data ? "normal" : "warning")
            }
          >
            <i />
            {ready.isError
              ? "API offline"
              : ready.data
                ? "API connected"
                : "Connecting"}
          </div>
          <a
            className="bell"
            aria-label={"Maintenance alerts: " + alerts}
            href="#maintenance"
          >
            <Bell />
            {!!alerts && <i />}
          </a>
        </header>
        <main data-view={pages[page][0]}>
          <div className="title">
            <div>
              <h1>{pages[page][1]}</h1>
              <p>
                {
                  [
                    "Turbofan engine health and remaining useful life",
                    "Review engine condition and operating settings",
                    "Explore historical sensor signals",
                    "Remaining useful life from registered models",
                    "FD001 validation and official test results",
                    "TreeSHAP contributions to remaining useful life",
                    "Model registry and distribution monitoring",
                    "Review simulated alerts and track follow-up actions",
                  ][page]
                }
              </p>
            </div>
            <span className="dataset">
              <Database />
              NASA C-MAPSS <b>Dataset FD001</b>
            </span>
          </div>
          {replay && range.data && (
            <section className="replay">
              <div className="sim">
                <i />
                Simulation
              </div>
              <strong>Historical replay</strong>
              <div className="controls">
                <button
                  aria-label="Reset replay"
                  title="Reset to cycle 30"
                  onClick={() => jump(30)}
                >
                  <RotateCcw />
                </button>
                <button
                  aria-label="Previous cycle"
                  onClick={() => jump(cycle - 1)}
                  disabled={cycle === 30}
                >
                  <Rewind />
                </button>
                <button
                  className="play"
                  aria-label={play ? "Pause replay" : "Play replay"}
                  onClick={() => {
                    lastStep.current = performance.now();
                    if (cycle === end) seek(30);
                    run(!play);
                  }}
                >
                  {play ? <Pause /> : <Play />}
                </button>
                <button
                  aria-label="Next cycle"
                  onClick={() => jump(cycle + 1)}
                  disabled={cycle === end}
                >
                  <FastForward />
                </button>
              </div>
              <input
                type="range"
                aria-label="Replay cycle"
                min={30}
                max={end}
                value={cycle}
                style={{
                  background:
                    "linear-gradient(to right,var(--accent) " +
                    ((cycle - 30) / (end - 30)) * 100 +
                    "%,var(--rail) 0)",
                }}
                onChange={(e) => jump(+e.target.value)}
              />
              <span className="counter">
                Cycle <b>{cycle}</b> / {end}
              </span>
              <select
                aria-label="Replay speed"
                value={speed}
                onChange={(e) => rate(+e.target.value)}
              >
                {[0.5, 1, 2, 4, 8].map((n) => (
                  <option value={n} key={n}>
                    {n}×
                  </option>
                ))}
              </select>
            </section>
          )}
          {err ? (
            <State error={err} />
          ) : !q.data || !registry.data || !range.data ? (
            <State />
          ) : !asset ? (
            <div className="state">No engines available.</div>
          ) : (
            <div className="stack" aria-busy={q.isFetching}>
              {page === 0 ? (
                <Fleet ctx={ctx} />
              ) : page === 1 || page === 2 ? (
                <Sensors key={page} ctx={ctx} explore={page === 2} />
              ) : page === 3 ? (
                <Predictions ctx={ctx} />
              ) : page === 4 ? (
                <Performance />
              ) : page === 5 ? (
                <Explain ctx={ctx} />
              ) : page === 6 ? (
                <Monitoring ctx={ctx} />
              ) : (
                <Maintenance ctx={ctx} />
              )}
            </div>
          )}
          <footer>
            FD001 / Educational simulation only. Not for aircraft maintenance
            decisions.
          </footer>
        </main>
      </div>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={new QueryClient()}>
    <App />
  </QueryClientProvider>,
);
