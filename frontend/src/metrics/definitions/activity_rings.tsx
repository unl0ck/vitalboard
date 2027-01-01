import { CircleDot } from "lucide-react";
import { BarChart } from "@/charts/charts";
import { type Ring, Rings } from "@/charts/small";
import * as format from "@/ui/format";
import { columns } from "../slots";
import { type DetailProps, defineMetric, type PreviewProps } from "../types";

const PARTS = [
  { key: "move", name: "Bewegung", unit: "kcal", color: "var(--activity)" },
  { key: "exercise", name: "Training", unit: "min", color: "var(--mind)" },
  { key: "stand", name: "Stehen", unit: "Std.", color: "var(--sleep)" },
] as const;

const rings = (extra: Record<string, unknown>): Ring[] =>
  PARTS.map((p) => ({
    name: p.name,
    color: p.color,
    value: Number(extra[p.key] ?? 0),
    goal: Number(extra[`${p.key}_goal`] ?? 0),
  }));

function Summary({ extra }: { extra: Record<string, unknown> }) {
  return (
    <div className="flex items-center gap-4">
      <Rings rings={rings(extra)} />
      <dl className="space-y-1">
        {rings(extra).map((ring, i) => (
          <div key={ring.name}>
            <dt className="flex items-center gap-1.5 text-[13px] text-ink-2">
              <span className="size-2.5 rounded-full" style={{ background: ring.color }} />
              {ring.name}
            </dt>
            <dd className="font-semibold">
              {format.number(ring.value)} / {format.number(ring.goal)} {PARTS[i]?.unit}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Preview({ data }: PreviewProps) {
  const latest = data[0]?.latest;
  return latest ? <Summary extra={latest.extra} /> : null;
}

function Chart({ series: [series] }: DetailProps) {
  if (!series) return null;
  const { slots, points } = columns(series);
  if (series.range === "day") {
    const extra = points.find((p) => p)?.extra;
    // Ringe sind Tageswerte ohne Stunden.
    return extra ? <Summary extra={extra} /> : <RingsOfDay />;
  }
  return (
    <div className="space-y-4">
      {PARTS.map((part) => (
        <div key={part.key}>
          <h2 className="font-semibold">
            {part.name} in {part.unit}
          </h2>
          <BarChart
            slots={slots}
            height={150}
            color={part.color}
            label={`${part.name} in ${part.unit}`}
            format={(v) => format.number(v)}
            data={points.map((p) => (p ? Number(p.extra[part.key] ?? 0) : null))}
            values={points.map((p) =>
              p ? `${format.number(Number(p.extra[part.key] ?? 0))} ${part.unit}` : null,
            )}
          />
        </div>
      ))}
    </div>
  );
}

const RingsOfDay = () => (
  <p className="text-ink-2">Die Ringe gibt es nur als Tageswert. Wähle „Woche“ oder länger.</p>
);

export default defineMetric({
  id: "activity_rings",
  metrics: ["activity_rings"],
  icon: CircleDot,
  Preview,
  Chart,
});
