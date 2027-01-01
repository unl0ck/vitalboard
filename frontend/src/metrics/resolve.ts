import type { Resolved } from "./MetricCard";
import { buildViews } from "./registry";
import type { MetricInfo, OverviewMetric } from "./types";

/** Verbindet Darstellungen mit Katalog und vorhandenen Daten. */
export function resolveViews(catalog: MetricInfo[], overview: OverviewMetric[]): Resolved[] {
  const infos = new Map(catalog.map((m) => [m.id, m]));
  const values = new Map(overview.map((m) => [m.id, m]));
  return buildViews(catalog).map((view) => {
    const metrics = view.metrics.map((id) => infos.get(id) as MetricInfo);
    return {
      view,
      metrics,
      data: view.metrics.flatMap((id) => values.get(id) ?? []),
      name: view.name ?? (metrics[0] as MetricInfo).name,
    };
  });
}
