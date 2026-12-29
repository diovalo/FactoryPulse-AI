import { useEffect, useRef } from "react";
import * as ec from "echarts/core";
import { BarChart, LineChart } from "echarts/charts";
import {
  TooltipComponent,
  GridComponent,
  LegendComponent,
  DataZoomComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
ec.use([
  SVGRenderer,
  BarChart,
  LineChart,
  TooltipComponent,
  GridComponent,
  LegendComponent,
  DataZoomComponent,
]);
export const teal = "#2dd4bf",
  blue = "#71a6ff",
  muted = "#98aabe";
const axis = {
  axisLabel: { color: muted, fontSize: 11 },
  axisLine: { show: false },
  axisTick: { show: false },
  splitLine: { show: false },
};
export const y = {
  ...axis,
  type: "value",
  splitLine: { show: true, lineStyle: { color: "#263646", type: "dashed" } },
};
export const x = (data: string[]) => ({ ...axis, type: "category", data });
export function Chart({
  option,
  height = 246,
  label,
  click,
}: {
  option: ec.EChartsCoreOption;
  height?: number;
  label: string;
  click?: (i: number) => void;
}) {
  const el = useRef<HTMLDivElement>(null),
    chart = useRef<ec.ECharts | null>(null);
  useEffect(() => {
    const instance = ec.init(el.current!, undefined, { renderer: "svg" });
    chart.current = instance;
    const resize = new ResizeObserver(() => instance.resize());
    resize.observe(el.current!);
    return () => {
      resize.disconnect();
      instance.dispose();
    };
  }, []);
  useEffect(() => {
    const c = chart.current!;
    c.setOption(
      {
        animation: false,
        textStyle: { fontFamily: "Inter Variable, sans-serif" },
        color: [teal, blue, "#ffc25c", "#c39afb"],
        grid: { top: 15, bottom: 32, left: 46, right: 15 },
        tooltip: {
          trigger: "axis",
          confine: true,
          backgroundColor: "#172636",
          borderColor: "#364959",
          textStyle: { color: "#edf3fb", fontSize: 12 },
          valueFormatter: (n: number) => Number(n).toFixed(2),
        },
        ...option,
      },
      true,
    );
    c.off("click");
    if (click) c.on("click", (p) => click(p.dataIndex));
  }, [option, click]);
  return (
    <div
      ref={el}
      role="img"
      aria-label={label}
      style={{ height, minWidth: 0, width: "100%" }}
    />
  );
}
export function Bars({
  data,
  label,
  signed = false,
  decimals = 2,
  threshold,
}: {
  data: Record<string, number>;
  label: string;
  signed?: boolean;
  decimals?: number;
  threshold?: number;
}) {
  const entries = Object.entries(data)
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
    .slice(0, 14)
    .reverse();
  return (
    <Chart
      label={label}
      height={Math.max(230, entries.length * 25 + 46)}
      option={{
        grid: { left: 110, right: 60, top: 8, bottom: 26 },
        yAxis: x(entries.map(([n]) => n)),
        xAxis: y,
        series: [
          {
            name: label,
            type: "bar",
            barMaxWidth: 12,
            data: entries.map(([, n]) => ({
              value: n,
              itemStyle: {
                color:
                  threshold !== undefined && n >= threshold
                    ? "#f8b650"
                    : signed && n < 0
                      ? "#ff8b70"
                      : teal,
                borderRadius: 0,
              },
              label: {
                show: true,
                position: n < 0 ? "left" : "right",
                color: "#b8cadd",
                formatter: n.toFixed(decimals),
              },
            })),
          },
        ],
      }}
    />
  );
}
