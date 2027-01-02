import { BarChart, Legend, LineChart, RangeChart } from "@/charts/charts";
import { Sparkline } from "@/charts/small";
import * as format from "@/ui/format";
import { CATEGORIES } from "./categories";
import { columns } from "./slots";
import type { DetailProps, MetricInfo, PreviewProps } from "./types";

export const text = (metric: MetricInfo, value: number) =>
  format.quantity(value, metric.unit, metric.decimals);

/** Die letzten n Tage bis heute, Lücken als null. */
export function recent(
  days: { day: string; value: number }[],
  today: string,
  count: number,
): (number | null)[] {
  const byDay = new Map(days.map((d) => [d.day, d.value]));
  return Array.from({ length: count }, (_, i) => {
    const date = format.parseDay(today);
    date.setDate(date.getDate() - (count - 1 - i));
    return byDay.get(format.isoDay(date)) ?? null;
  });
}

export function DefaultPreview({ metrics, data, today }: PreviewProps) {
  const metric = metrics[0] as MetricInfo;
  const sum = metric.aggregation === "sum";
  return (
    <Sparkline
      data={recent(data[0]?.days ?? [], today, sum ? 7 : 14)}
      bars={sum}
      connect={metric.aggregation === "latest"}
      color={CATEGORIES[metric.category].color}
      label={`${metric.name}, letzte ${sum ? 7 : 14} Tage`}
    />
  );
}

export function DefaultChart({ metrics, series: [series], usual }: DetailProps) {
  const metric = metrics[0] as MetricInfo;
  if (!series) return null;
  const { slots, points } = columns(series);
  const color = CATEGORIES[metric.category].color;
  const value = (v: number) => text(metric, v);
  const frame = {
    usual,
    slots,
    label: `${metric.name}${series.summary ? `, ${value(series.summary.value)}` : ""}`,
    format: (v: number) => format.number(v, metric.decimals),
    values: points.map((p) => (p ? value(p.value) : null)),
  };
  const data = points.map((p) => p?.value ?? null);

  if (metric.aggregation === "sum") {
    const average = series.range !== "day" && series.summary ? series.summary.value : null;
    return (
      <BarChart
        {...frame}
        data={data}
        color={color}
        average={average === null ? undefined : { value: average, label: `Ø ${value(average)}` }}
      />
    );
  }
  if (metric.aggregation === "average") {
    return (
      <>
        <RangeChart
          {...frame}
          color={color}
          values={points.map((p) =>
            p
              ? `${value(p.value)} (${format.number(p.low, metric.decimals)} bis ${value(p.high)})`
              : null,
          )}
          data={points.map((p) => (p ? { low: p.low, mid: p.value, high: p.high } : null))}
        />
        <Legend entries={[{ name: "Punkt: Mittel, Balken: Minimum bis Maximum", color }]} />
      </>
    );
  }
  return <LineChart {...frame} connect series={[{ name: metric.name, color, data }]} />;
}
