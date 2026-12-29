import { useQuery } from "@tanstack/react-query";
export type Status = "normal" | "warning" | "critical";
export type Engine = {
  engine: number;
  cycle: number;
  prediction: number;
  version: number;
  status: Status;
};
export type Registry = {
  registry: string;
  champion: number;
  versions: { version: number; model: string; run_id: string }[];
};
export type History = {
  history: { cycle: number; readings: Record<string, number> }[];
};
export type Ctx = {
  fleet: Engine[];
  asset: Engine;
  registry: Registry;
  cycle: number;
  version: number;
  choose: (n: number) => void;
  open: (n: number) => void;
};
export const names: Record<string, string> = {
  forest: "Random Forest",
  naive: "Mean baseline",
  xgboost: "XGBoost",
  lstm: "LSTM",
  linear: "Linear Regression",
};
export const color = {
  normal: "#2dd4bf",
  warning: "#f8b650",
  critical: "#ff6876",
};
export const id = (n: number) => "ENG-" + String(n).padStart(3, "0");
export const fmt = (n: number, d = 1) =>
  n.toLocaleString("en-US", {
    maximumFractionDigits: d,
    minimumFractionDigits: d,
  });
export const sensor = (n: number) => "s" + String(n).padStart(2, "0");
export const advance = (n: number, end: number) => Math.min(end, n + 1);
export function filterFleet(rows: Engine[], term: string, status: string) {
  return rows.filter(
    (r) =>
      (!status || r.status === status) &&
      id(r.engine).toLowerCase().includes(term.trim().toLowerCase()),
  );
}
export async function request<T>(
  path: string,
  signal?: AbortSignal,
  body?: unknown,
): Promise<T> {
  const res = await fetch(path === "/ready" ? path : "/api/v1" + path, {
    signal: AbortSignal.any([
      AbortSignal.timeout(45000),
      ...(signal ? [signal] : []),
    ]),
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!res.ok) {
    const msg = await res.json().catch(() => ({}));
    throw Error(
      typeof msg.detail === "string"
        ? msg.detail
        : "Request failed (" + res.status + ")",
    );
  }
  return res.json();
}
export function useApi<T>(path: string, enabled = true) {
  return useQuery<T>({
    queryKey: [path],
    queryFn: ({ signal }) => request<T>(path, signal),
    enabled,
    staleTime: 60000,
    retry: 1,
    placeholderData: (prev, q) =>
      q?.queryKey[0]?.toString().split("?")[0] === path.split("?")[0]
        ? prev
        : undefined,
  });
}
