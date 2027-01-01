/** Kleine Diagramme ohne Achsen für Karten. */

export function Sparkline({
  data,
  color,
  bars = false,
  connect = false,
  label,
}: {
  data: (number | null)[];
  color: string;
  bars?: boolean;
  connect?: boolean;
  label: string;
}) {
  const numbers = data.filter((v) => v !== null);
  const max = Math.max(...numbers, bars ? 0 : Number.NEGATIVE_INFINITY);
  const min = bars ? 0 : Math.min(...numbers);
  const step = 100 / Math.max(data.length, 1);
  const y = (v: number) => (max === min ? 24 : 44 - ((v - min) / (max - min)) * 40);
  let open = false;
  const line = data
    .map((v, i) => {
      if (v === null) {
        if (!connect) open = false;
        return "";
      }
      const command = open ? "L" : "M";
      open = true;
      return `${command}${step * (i + 0.5)},${y(v)}`;
    })
    .join("");
  return (
    <svg
      viewBox="0 0 100 48"
      preserveAspectRatio="none"
      className="h-12 w-full"
      role="img"
      aria-label={label}
    >
      {bars ? (
        data.map((v, i) =>
          v === null ? null : (
            <rect
              // biome-ignore lint/suspicious/noArrayIndexKey: feste Spalten
              key={i}
              x={step * i + step * 0.15}
              y={y(v)}
              width={step * 0.7}
              height={Math.max(44 - y(v), 1)}
              rx={1}
              style={{ fill: color }}
            />
          ),
        )
      ) : (
        <>
          <path
            d={line}
            fill="none"
            strokeWidth={2}
            vectorEffect="non-scaling-stroke"
            style={{ stroke: color }}
          />
          {data.map((v, i) => {
            const alone =
              !connect && (data[i - 1] ?? null) === null && (data[i + 1] ?? null) === null;
            return v === null || !alone ? null : (
              <path
                // biome-ignore lint/suspicious/noArrayIndexKey: feste Spalten
                key={i}
                d={`M${step * (i + 0.5)},${y(v)}h0`}
                strokeWidth={5}
                strokeLinecap="round"
                vectorEffect="non-scaling-stroke"
                style={{ stroke: color }}
              />
            );
          })}
        </>
      )}
    </svg>
  );
}

export interface Ring {
  name: string;
  value: number;
  goal: number;
  color: string;
}

export function Rings({ rings, size = 128 }: { rings: Ring[]; size?: number }) {
  const width = size / 10;
  const label = rings.map((r) => `${r.name} ${Math.round(r.value)} von ${r.goal}`).join(", ");
  return (
    <svg width={size} height={size} role="img" aria-label={label} className="shrink-0">
      {rings.map((ring, i) => {
        const radius = size / 2 - width / 2 - i * (width + 2);
        const length = 2 * Math.PI * radius;
        const share = ring.goal > 0 ? Math.min(ring.value / ring.goal, 1) : 0;
        const common = { cx: size / 2, cy: size / 2, r: radius, fill: "none", strokeWidth: width };
        return (
          <g key={ring.name} transform={`rotate(-90 ${size / 2} ${size / 2})`}>
            <circle {...common} style={{ stroke: ring.color }} opacity={0.18} />
            {share > 0 && (
              <circle
                {...common}
                strokeLinecap="round"
                strokeDasharray={`${length * share} ${length}`}
                style={{ stroke: ring.color }}
              />
            )}
          </g>
        );
      })}
    </svg>
  );
}
