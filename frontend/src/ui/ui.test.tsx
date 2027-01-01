// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { BarChart } from "@/charts/charts";
import { labelIndices, niceScale } from "@/charts/scale";
import { safeTarget } from "@/features/target";
import { columns } from "@/metrics/slots";
import type { Series } from "@/metrics/types";
import { Delta } from "./Delta";
import * as format from "./format";

beforeAll(() => {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
});
afterEach(cleanup);

describe("format", () => {
  it("writes German numbers and durations", () => {
    expect(format.number(8123)).toBe("8.123");
    expect(format.quantity(81.4, "kg", 1)).toBe("81,4 kg");
    expect(format.hours(7.4)).toBe("7 Std. 24 Min.");
    expect(format.hours(0.5)).toBe("30 Min.");
    expect(format.hours(8)).toBe("8 Std.");
  });
  it("names today and yesterday", () => {
    expect(format.day("2026-01-05", "2026-01-05")).toBe("Heute");
    expect(format.day("2026-01-04T08:00", "2026-01-05")).toBe("Gestern");
    expect(format.day("2025-12-31", "2026-01-01")).toBe("Gestern");
    expect(format.day("2026-01-02", "2026-01-05")).toBe("Fr., 2. Januar");
    expect(format.day("2025-01-02", "2026-01-05")).toContain("2025");
  });
});

describe("scale", () => {
  it("uses round ticks, at most four", () => {
    expect(niceScale(0, 11234, true).ticks).toEqual([0, 5000, 10000, 15000]);
    for (const [low, high] of [
      [58, 63],
      [0.1, 0.35],
      [36.4, 36.9],
      [0, 7],
    ] as const) {
      const scale = niceScale(low, high, false);
      expect(scale.ticks.length).toBeLessThanOrEqual(4);
      expect(scale.min).toBeLessThanOrEqual(low);
      expect(scale.max).toBeGreaterThanOrEqual(high);
    }
  });
  it("copes with equal and missing values", () => {
    const same = niceScale(70, 70, false);
    expect(same.max).toBeGreaterThan(same.min);
    expect(niceScale(0, 0, true).min).toBe(0);
    const empty = niceScale(Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, true);
    expect(empty.ticks.every(Number.isFinite)).toBe(true);
  });
  it("keeps the last label when thinning", () => {
    expect(labelIndices(30, 300)).toContain(29);
    expect(labelIndices(7, 700)).toHaveLength(7);
  });
});

it("refuses foreign redirect targets", () => {
  expect(safeTarget("/daten")).toBe("/daten");
  for (const bad of ["//boese.example", "/\\boese.example", "https://boese.example", null]) {
    expect(safeTarget(bad)).toBe("/");
  }
});

it("leaves gaps for missing days", () => {
  const series = {
    range: "week",
    bucket: "day",
    first: "2026-01-01",
    last: "2026-01-07",
    points: [{ at: "2026-01-03", value: 5, low: 5, high: 5, days: 1, extra: {} }],
  } as unknown as Series;
  const { slots, points } = columns(series);
  expect(slots).toHaveLength(7);
  expect(points.map((p) => p?.value ?? null)).toEqual([null, null, 5, null, null, null, null]);
});

describe("Delta", () => {
  const tone = (change: number, better: boolean | null) =>
    render(<Delta change={change} text="x" higherIsBetter={better} />).container.firstElementChild
      ?.className;
  it("colours only when a direction is better", () => {
    expect(tone(1, true)).toContain("text-good");
    expect(tone(1, false)).toContain("text-bad");
    expect(tone(-1, false)).toContain("text-good");
    expect(tone(-1, null)).toContain("text-ink-2");
    expect(tone(0, true)).toContain("text-ink-2");
  });
});

it("selects bars with arrow keys and shows the same values as a table", () => {
  const slots = ["a", "b", "c"].map((key) => ({ key, label: key, title: `Tag ${key}` }));
  render(
    <BarChart
      slots={slots}
      values={["1 Schritt", null, "3 Schritte"]}
      data={[1, null, 3]}
      color="red"
      label="Schritte"
      format={String}
    />,
  );
  const group = screen.getByRole("group");
  fireEvent.keyDown(group, { key: "ArrowLeft" });
  expect(screen.getByText("Tag c: 3 Schritte")).toBeTruthy();
  // Die Lücke wird übersprungen.
  fireEvent.keyDown(group, { key: "ArrowLeft" });
  expect(screen.getByText("Tag a: 1 Schritt")).toBeTruthy();
  fireEvent.click(screen.getByText("Als Tabelle anzeigen"));
  const rows = within(screen.getByRole("table")).getAllByRole("row");
  expect(rows.map((r) => r.textContent)).toEqual(["ZeitWert", "Tag a1 Schritt", "Tag c3 Schritte"]);
});
