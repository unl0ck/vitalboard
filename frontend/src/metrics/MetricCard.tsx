import { Link } from "react-router";
import { Card } from "@/ui/Card";
import * as format from "@/ui/format";
import { CATEGORIES } from "./categories";
import { DefaultPreview, text } from "./defaults";
import type { MetricInfo, MetricView, OverviewMetric } from "./types";

export interface Resolved {
  view: MetricView;
  metrics: MetricInfo[];
  data: OverviewMetric[];
  name: string;
}

export function latestText({ metrics, data }: Resolved): string {
  const [first, second] = data;
  const metric = metrics[0] as MetricInfo;
  if (!first) return "";
  if (second) {
    return `${format.number(first.latest.value)}/${format.number(second.latest.value)} ${metric.unit}`;
  }
  return text(metric, first.latest.value);
}

export function ViewIcon({ resolved, size = 18 }: { resolved: Resolved; size?: number }) {
  const category = CATEGORIES[(resolved.metrics[0] as MetricInfo).category];
  const Icon = resolved.view.icon ?? category.icon;
  return <Icon size={size} aria-hidden style={{ color: category.color }} />;
}

export function MetricCard({ resolved, today }: { resolved: Resolved; today: string }) {
  const { view, metrics, data, name } = resolved;
  const Preview = view.Preview ?? DefaultPreview;
  const rings = metrics[0]?.aggregation === "rings";
  return (
    <Link to={`/messwerte/${view.id}`} className="block">
      <Card className="h-full space-y-2">
        <div className="flex items-center gap-2">
          <ViewIcon resolved={resolved} />
          <h2 className="font-semibold">{name}</h2>
          <span className="ml-auto text-[13px] text-ink-2">
            {data[0] && format.day(data[0].latest.day, today)}
          </span>
        </div>
        {!rings && <p className="font-semibold text-[28px]">{latestText(resolved)}</p>}
        <Preview metrics={metrics} data={data} today={today} />
      </Card>
    </Link>
  );
}
