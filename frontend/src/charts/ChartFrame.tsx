import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { labelIndices, niceScale } from "./scale";

export interface Slot {
  key: string;
  /** Kurz, an der Achse. */
  label: string;
  /** Ausführlich, über dem Diagramm und in der Tabelle. */
  title: string;
}

export interface Geometry {
  x: (index: number) => number;
  y: (value: number) => number;
  band: number;
  baseline: number;
  selected: number | null;
}

export interface FrameProps {
  slots: Slot[];
  /** Text je Spalte, null ohne Daten. */
  values: (string | null)[];
  extent: [number, number];
  fromZero?: boolean;
  label: string;
  format: (value: number) => string;
  average?: { value: number; label: string };
  /** Üblicher Bereich als Band im Hintergrund. */
  usual?: { low: number; high: number };
  height?: number;
  children: (geometry: Geometry) => ReactNode;
}

const PAD = { top: 10, right: 8, bottom: 22, left: 44 };

export function ChartFrame({
  slots,
  values,
  extent,
  fromZero = false,
  label,
  format,
  average,
  usual,
  height = 220,
  children,
}: FrameProps) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(320);
  const [selected, setSelected] = useState<number | null>(null);
  const [table, setTable] = useState(false);

  useEffect(() => {
    if (!box.current) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry?.contentRect.width) setWidth(entry.contentRect.width);
    });
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  const scale = niceScale(
    Math.min(extent[0], usual?.low ?? extent[0]),
    Math.max(extent[1], usual?.high ?? extent[1]),
    fromZero,
  );
  const inner = width - PAD.left - PAD.right;
  const band = inner / Math.max(slots.length, 1);
  const bottom = height - PAD.bottom;
  const x = (i: number) => PAD.left + band * (i + 0.5);
  const y = (v: number) =>
    bottom - ((v - scale.min) / (scale.max - scale.min)) * (bottom - PAD.top);
  const filled = values.flatMap((value, i) => (value === null ? [] : [i]));
  const active = selected !== null && selected < slots.length ? selected : null;

  const move = (event: KeyboardEvent) => {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step || !filled.length) return;
    event.preventDefault();
    const at = active === null ? -1 : filled.indexOf(active);
    const next = at < 0 ? filled.length - 1 : (at + step + filled.length) % filled.length;
    setSelected(filled[next] ?? null);
  };

  return (
    <div ref={box}>
      <p aria-live="polite" className="min-h-6 text-ink-2">
        {active === null ? "" : `${slots[active]?.title}: ${values[active] ?? "keine Daten"}`}
      </p>
      {/* biome-ignore lint/a11y/useSemanticElements: ein fieldset ist hier kein Formular */}
      <div
        role="group"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: Auswahl mit den Pfeiltasten
        tabIndex={0}
        onKeyDown={move}
        aria-label={`${label}. Pfeiltasten wählen.`}
      >
        <svg width={width} height={height} role="img" aria-label={label} className="block">
          {scale.ticks.map((tick) => (
            <g key={tick}>
              <line
                x1={PAD.left}
                x2={width - PAD.right}
                y1={y(tick)}
                y2={y(tick)}
                className="stroke-grid"
              />
              <text
                x={PAD.left - 6}
                y={y(tick) + 4}
                textAnchor="end"
                className="fill-ink-2 text-[11px] tabular-nums"
              >
                {format(tick)}
              </text>
            </g>
          ))}
          {usual && (
            <rect
              x={PAD.left}
              width={inner}
              y={y(usual.high)}
              height={Math.max(y(usual.low) - y(usual.high), 1)}
              className="fill-ink-2"
              opacity={0.12}
            />
          )}
          {children({ x, y, band, baseline: y(scale.min), selected: active })}
          {average && (
            <g>
              <line
                x1={PAD.left}
                x2={width - PAD.right}
                y1={y(average.value)}
                y2={y(average.value)}
                className="stroke-ink-2"
                strokeWidth={1.5}
                strokeDasharray="6 4"
              />
              <text
                x={width - PAD.right}
                y={y(average.value) - 4}
                textAnchor="end"
                className="fill-ink-2 text-[11px]"
              >
                {average.label}
              </text>
            </g>
          )}
          {labelIndices(slots.length, inner).map((i) => (
            <text
              key={slots[i]?.key}
              x={x(i)}
              y={height - 6}
              textAnchor="middle"
              className="fill-ink-2 text-[11px] tabular-nums"
            >
              {slots[i]?.label}
            </text>
          ))}
          {/* Die ganze Spalte ist die Trefferfläche. */}
          {slots.map((slot, i) => (
            <rect
              key={slot.key}
              x={PAD.left + band * i}
              y={0}
              width={band}
              height={bottom}
              fill="transparent"
              onPointerEnter={() => setSelected(i)}
              onPointerDown={() => setSelected(i)}
            />
          ))}
        </svg>
      </div>
      <button
        type="button"
        aria-expanded={table}
        onClick={() => setTable(!table)}
        className="min-h-11 text-[13px] text-ink-2 underline"
      >
        {table ? "Tabelle ausblenden" : "Als Tabelle anzeigen"}
      </button>
      {table && (
        <div className="max-h-72 overflow-auto">
          <table className="w-full text-[13px] tabular-nums">
            <caption className="sr-only">{label}</caption>
            <thead>
              <tr className="text-left text-ink-2">
                <th className="py-1 font-medium">Zeit</th>
                <th className="py-1 text-right font-medium">Wert</th>
              </tr>
            </thead>
            <tbody>
              {filled.map((i) => (
                <tr key={slots[i]?.key} className="border-line border-t">
                  <td className="py-1">{slots[i]?.title}</td>
                  <td className="py-1 text-right">{values[i]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
