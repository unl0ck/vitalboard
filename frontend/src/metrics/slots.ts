import type { Slot } from "@/charts/ChartFrame";
import * as format from "@/ui/format";
import type { Series } from "./types";

export type Point = Series["points"][number];

function starts(series: Series): { key: string; label: string; title: string }[] {
  if (series.bucket === "hour") {
    return Array.from({ length: 24 }, (_, hour) => {
      const h = String(hour).padStart(2, "0");
      return { key: `${series.first}T${h}:00`, label: h, title: `${h}:00 Uhr` };
    });
  }
  const slots = [];
  const date = format.parseDay(series.first);
  while (format.isoDay(date) <= series.last) {
    const key = format.isoDay(date);
    if (series.bucket === "month") {
      slots.push({ key, label: format.monthName(key), title: format.monthYear(key) });
      date.setMonth(date.getMonth() + 1);
    } else if (series.bucket === "week") {
      slots.push({ key, label: format.shortDay(key), title: `Woche ab ${format.day(key)}` });
      date.setDate(date.getDate() + 7);
    } else {
      const label = series.range === "week" ? format.weekday(key) : format.shortDay(key);
      slots.push({ key, label, title: format.day(key) });
      date.setDate(date.getDate() + 1);
    }
  }
  return slots;
}

/** Alle Spalten des Zeitraums. Ohne Daten bleibt der Punkt null: eine Lücke, keine Null. */
export function columns(series: Series): { slots: Slot[]; points: (Point | null)[] } {
  const slots = starts(series);
  const byKey = new Map(series.points.map((point) => [point.at, point]));
  return { slots, points: slots.map((slot) => byKey.get(slot.key) ?? null) };
}
