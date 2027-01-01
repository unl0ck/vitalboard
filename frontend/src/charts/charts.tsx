import { ChartFrame, type FrameProps } from "./ChartFrame";

type Base = Omit<FrameProps, "children" | "extent" | "fromZero">;

const extentOf = (numbers: number[], more: number[] = []): [number, number] => {
  const all = [...numbers, ...more];
  return [Math.min(...all), Math.max(...all)];
};

/** Balken mit rundem Kopf und gerader Grundlinie. */
function bar(x: number, top: number, width: number, baseline: number) {
  const r = Math.min(4, width / 2, Math.max(baseline - top, 0));
  const left = x - width / 2;
  return `M${left},${baseline}V${top + r}q0,${-r} ${r},${-r}h${width - 2 * r}q${r},0 ${r},${r}V${baseline}Z`;
}

const barWidth = (band: number) => Math.max(1, Math.min(24, band - 2));

export function BarChart({
  data,
  color,
  ...frame
}: Base & { data: (number | null)[]; color: string }) {
  const numbers = data.filter((v) => v !== null);
  const average = frame.average ? [frame.average.value] : [];
  return (
    <ChartFrame {...frame} fromZero extent={extentOf(numbers, average)}>
      {({ x, y, band, baseline, selected }) =>
        data.map((value, i) =>
          value === null ? null : (
            <path
              key={frame.slots[i]?.key}
              d={bar(x(i), y(value), barWidth(band), baseline)}
              style={{ fill: color }}
              opacity={selected === null || selected === i ? 1 : 0.45}
            />
          ),
        )
      }
    </ChartFrame>
  );
}

export interface Series {
  name: string;
  color: string;
  data: (number | null)[];
}

/** Bei fehlenden Werten wird die Linie unterbrochen. */
function path(
  data: (number | null)[],
  x: (i: number) => number,
  y: (v: number) => number,
  connect: boolean,
) {
  let open = false;
  return data
    .map((value, i) => {
      if (value === null) {
        if (!connect) open = false;
        return "";
      }
      const command = open ? "L" : "M";
      open = true;
      return `${command}${x(i)},${y(value)}`;
    })
    .join("");
}

export function Legend({ entries }: { entries: { name: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-ink-2">
      {entries.map((entry) => (
        <li key={entry.name} className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full" style={{ background: entry.color }} />
          {entry.name}
        </li>
      ))}
    </ul>
  );
}

/** connect: für seltene Messungen die Linie über Lücken hinweg ziehen. */
export function LineChart({
  series,
  connect = false,
  ...frame
}: Base & { series: Series[]; connect?: boolean }) {
  const numbers = series.flatMap((s) => s.data.filter((v) => v !== null));
  const dots = frame.slots.length <= 31;
  return (
    <div>
      <ChartFrame {...frame} extent={extentOf(numbers)}>
        {({ x, y, selected }) =>
          series.map((s) => (
            <g key={s.name}>
              <path
                d={path(s.data, x, y, connect)}
                fill="none"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                style={{ stroke: s.color }}
              />
              {s.data.map((value, i) => {
                // Einzelne Werte ohne Nachbarn wären sonst unsichtbar.
                const alone =
                  !connect && (s.data[i - 1] ?? null) === null && (s.data[i + 1] ?? null) === null;
                if (value === null || !(dots || alone || selected === i)) return null;
                return (
                  <circle
                    key={frame.slots[i]?.key}
                    cx={x(i)}
                    cy={y(value)}
                    r={4}
                    strokeWidth={2}
                    className="stroke-surface"
                    style={{ fill: s.color }}
                  />
                );
              })}
            </g>
          ))
        }
      </ChartFrame>
      {series.length > 1 && <Legend entries={series} />}
    </div>
  );
}

export interface RangeValue {
  low: number;
  mid: number;
  high: number;
}

export function RangeChart({
  data,
  color,
  ...frame
}: Base & { data: (RangeValue | null)[]; color: string }) {
  const values = data.filter((v) => v !== null);
  return (
    <ChartFrame {...frame} extent={extentOf(values.flatMap((v) => [v.low, v.high]))}>
      {({ x, y, band, selected }) =>
        data.map((value, i) =>
          value === null ? null : (
            <g key={frame.slots[i]?.key} opacity={selected === null || selected === i ? 1 : 0.45}>
              <line
                x1={x(i)}
                x2={x(i)}
                y1={y(value.high)}
                y2={y(value.low)}
                strokeWidth={Math.max(2, Math.min(8, band - 2))}
                strokeLinecap="round"
                style={{ stroke: color }}
                opacity={0.35}
              />
              <circle cx={x(i)} cy={y(value.mid)} r={4} style={{ fill: color }} />
            </g>
          ),
        )
      }
    </ChartFrame>
  );
}

export function StackedBarChart({
  series,
  totals,
  ...frame
}: Base & { series: Series[]; totals: (number | null)[] }) {
  const numbers = totals.filter((v) => v !== null);
  return (
    <div>
      <ChartFrame {...frame} fromZero extent={extentOf(numbers)}>
        {({ x, y, band, selected }) =>
          totals.map((total, i) => {
            if (total === null) return null;
            let sum = 0;
            return (
              <g key={frame.slots[i]?.key} opacity={selected === null || selected === i ? 1 : 0.45}>
                {series.map((s) => {
                  const value = s.data[i] ?? 0;
                  if (value <= 0) return null;
                  const from = y(sum);
                  sum += value;
                  // 2 px Lücke zwischen den Abschnitten.
                  const tall = Math.max(from - y(sum) - 2, 1);
                  return (
                    <rect
                      key={s.name}
                      x={x(i) - barWidth(band) / 2}
                      y={y(sum)}
                      width={barWidth(band)}
                      height={tall}
                      rx={2}
                      style={{ fill: s.color }}
                    />
                  );
                })}
              </g>
            );
          })
        }
      </ChartFrame>
      <Legend entries={series} />
    </div>
  );
}
