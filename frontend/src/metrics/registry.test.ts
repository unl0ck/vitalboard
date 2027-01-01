import { expect, it } from "vitest";
import { resolveViews } from "./resolve";
import type { MetricInfo } from "./types";

const metric = (id: string) => ({ id, name: id, category: "heart" }) as MetricInfo;

it("gives every metric a view and merges blood pressure", () => {
  const catalog = ["blood_pressure_systolic", "blood_pressure_diastolic", "waist"].map(metric);
  const views = resolveViews(catalog, []);
  expect(views.map((v) => v.view.id)).toEqual(["blood_pressure", "waist"]);
  expect(views[0]?.name).toBe("Blutdruck");
});
