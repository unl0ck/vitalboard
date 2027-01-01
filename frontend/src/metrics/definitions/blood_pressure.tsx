import { Gauge } from "lucide-react";
import { LineChart } from "@/charts/charts";
import { Sparkline } from "@/charts/small";
import * as format from "@/ui/format";
import { recent } from "../defaults";
import { columns } from "../slots";
import { type DetailProps, defineMetric, type PreviewProps } from "../types";

function Preview({ data, today }: PreviewProps) {
  return (
    <Sparkline
      data={recent(data[0]?.days ?? [], today, 14)}
      color="var(--heart)"
      label="Blutdruck systolisch, letzte 14 Tage"
    />
  );
}

function Chart({ series: [upper, lower] }: DetailProps) {
  if (!upper || !lower) return null;
  const { slots, points: high } = columns(upper);
  const low = columns(lower).points;
  return (
    <LineChart
      slots={slots}
      label="Blutdruck in mmHg"
      format={(v) => format.number(v)}
      values={high.map((p, i) => {
        const other = low[i];
        return p && other ? `${format.number(p.value)}/${format.number(other.value)} mmHg` : null;
      })}
      series={[
        { name: "Systolisch", color: "var(--heart)", data: high.map((p) => p?.value ?? null) },
        { name: "Diastolisch", color: "var(--sleep)", data: low.map((p) => p?.value ?? null) },
      ]}
    />
  );
}

export default defineMetric({
  id: "blood_pressure",
  metrics: ["blood_pressure_systolic", "blood_pressure_diastolic"],
  name: "Blutdruck",
  icon: Gauge,
  Preview,
  Chart,
});
