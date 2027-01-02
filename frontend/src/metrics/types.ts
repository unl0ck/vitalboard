import type { LucideIcon } from "lucide-react";
import type { ComponentType } from "react";
import type { Schemas } from "@/api/client";

export type MetricInfo = Schemas["MetricOut"];
export type OverviewMetric = Schemas["OverviewMetric"];
export type Series = Schemas["SeriesOut"];
export type Category = MetricInfo["category"];

export interface PreviewProps {
  metrics: MetricInfo[];
  data: OverviewMetric[];
  today: string;
}
export interface DetailProps {
  metrics: MetricInfo[];
  series: Series[];
  /** Nur bei Tageswerten: für Stunden und Monatsmittel passt er nicht. */
  usual?: { low: number; high: number };
}

export interface MetricView {
  /** Adresse und Schlüssel zum Anheften. */
  id: string;
  /** Messgrößen aus der API. Mehrere erscheinen als eine Karte, etwa beim Blutdruck. */
  metrics: [string, ...string[]];
  /** Nur nötig, wenn er vom Namen der ersten Messgröße abweicht. */
  name?: string;
  icon?: LucideIcon;
  Preview?: ComponentType<PreviewProps>;
  Chart?: ComponentType<DetailProps>;
  /** Zusatzbereich unter dem Diagramm. */
  Extra?: ComponentType<DetailProps>;
}

export const defineMetric = (view: MetricView): MetricView => view;
