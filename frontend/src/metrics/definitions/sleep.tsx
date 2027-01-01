import { Moon } from "lucide-react";
import { Legend, StackedBarChart } from "@/charts/charts";
import { Sparkline } from "@/charts/small";
import * as format from "@/ui/format";
import { recent } from "../defaults";
import { columns } from "../slots";
import { type DetailProps, defineMetric, type PreviewProps, type Series } from "../types";

// Zahlen wie in HealthKit.
const STAGES: Record<number, { name: string; color: string; row: number }> = {
  2: { name: "Wach", color: "var(--activity)", row: 0 },
  5: { name: "REM", color: "var(--stage-rem)", row: 1 },
  3: { name: "Kern", color: "var(--stage-core)", row: 2 },
  4: { name: "Tief", color: "var(--stage-deep)", row: 3 },
  1: { name: "Schlaf ohne Phasen", color: "var(--sleep)", row: 2 },
};
const STACK = [
  ["deep", 4],
  ["core", 3],
  ["rem", 5],
  ["unspecified", 1],
] as const;

const minutes = (local: string) =>
  format.parseDay(local).getTime() / 60000 +
  Number(local.slice(11, 13)) * 60 +
  Number(local.slice(14, 16));

function Timeline({ series }: { series: Series }) {
  const stages = series.segments.filter((s) => s.stage in STAGES);
  if (!stages.length) return <p className="text-ink-2">Für diese Nacht gibt es keine Daten.</p>;
  const from = Math.min(...stages.map((s) => minutes(s.start)));
  const to = Math.max(...stages.map((s) => minutes(s.end)));
  const share = (t: number) => ((t - from) / Math.max(to - from, 1)) * 100;
  const clock = (local: string) => local.slice(11, 16);
  const first = stages.reduce((a, b) => (a.start < b.start ? a : b));
  const last = stages.reduce((a, b) => (a.end > b.end ? a : b));
  return (
    <div className="space-y-2">
      <svg
        viewBox="0 0 100 96"
        preserveAspectRatio="none"
        className="h-36 w-full"
        role="img"
        aria-label={`Schlafphasen von ${clock(first.start)} bis ${clock(last.end)} Uhr`}
      >
        {stages.map((s) => (
          <rect
            key={`${s.start}-${s.stage}`}
            x={share(minutes(s.start))}
            y={(STAGES[s.stage]?.row ?? 0) * 24 + 4}
            width={share(minutes(s.end)) - share(minutes(s.start))}
            height={18}
            style={{ fill: STAGES[s.stage]?.color }}
          />
        ))}
      </svg>
      <div className="flex justify-between text-[13px] text-ink-2">
        <span>{clock(first.start)}</span>
        <span>{clock(last.end)}</span>
      </div>
      <Legend
        entries={[...new Set(stages.map((s) => s.stage))]
          .sort((a, b) => (STAGES[a]?.row ?? 0) - (STAGES[b]?.row ?? 0))
          .map((stage) => STAGES[stage] as { name: string; color: string })}
      />
    </div>
  );
}

function Chart({ series: [series] }: DetailProps) {
  if (!series) return null;
  if (series.range === "day") return <Timeline series={series} />;
  const { slots, points } = columns(series);
  const part = (i: number, key: string) => Number(points[i]?.extra[key] ?? 0);
  const used = STACK.filter(([key]) => points.some((_, i) => part(i, key) > 0));
  return (
    <StackedBarChart
      slots={slots}
      label="Schlafdauer in Stunden"
      format={(v) => format.number(v, 1)}
      values={points.map((p) => (p ? format.hours(p.value) : null))}
      totals={points.map((p) => p?.value ?? null)}
      series={used.map(([key, stage]) => ({
        name: STAGES[stage]?.name ?? key,
        color: STAGES[stage]?.color ?? "var(--sleep)",
        data: points.map((_, i) => part(i, key)),
      }))}
    />
  );
}

function Preview({ data, today }: PreviewProps) {
  return (
    <Sparkline
      data={recent(data[0]?.days ?? [], today, 7)}
      bars
      color="var(--sleep)"
      label="Schlaf, letzte 7 Nächte"
    />
  );
}

export default defineMetric({ id: "sleep", metrics: ["sleep"], icon: Moon, Preview, Chart });
