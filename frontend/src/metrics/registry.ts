import type { MetricInfo, MetricView } from "./types";

const modules = import.meta.glob<{ default: MetricView }>("./definitions/*.tsx", { eager: true });
const custom = Object.values(modules).map((module) => module.default);

/** Eigene Darstellungen zuerst, danach alle übrigen Messgrößen mit Standarddarstellung. */
export function buildViews(catalog: MetricInfo[]): MetricView[] {
  const known = new Set(catalog.map((metric) => metric.id));
  const views = custom.filter((view) => view.metrics.every((id) => known.has(id)));
  const covered = new Set(views.flatMap((view) => view.metrics));
  const rest = catalog
    .filter((metric) => !covered.has(metric.id))
    .map((metric): MetricView => ({ id: metric.id, metrics: [metric.id] }));
  return [...views, ...rest];
}
