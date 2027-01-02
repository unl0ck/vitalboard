import { useQuery } from "@tanstack/react-query";
import { TrendingUp, TriangleAlert } from "lucide-react";
import { Link } from "react-router";
import { api, type Schemas, unwrap } from "@/api/client";
import { BarChart } from "@/charts/charts";
import { text } from "@/metrics/defaults";
import type { MetricInfo, MetricView } from "@/metrics/types";
import { Card, Section } from "@/ui/Card";
import { ErrorText } from "@/ui/Field";
import * as format from "@/ui/format";

const DISCLAIMER = "Orientierung, keine Diagnose.";
const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

export const useMetricInsights = (id: string | undefined) =>
  useQuery({
    queryKey: ["insights", id],
    queryFn: () =>
      unwrap(
        api.GET("/api/metrics/{metric_id}/insights", {
          params: { path: { metric_id: id ?? "" } },
        }),
      ),
    enabled: !!id,
  });

/** Die Seite einer Messgröße, auch wenn mehrere zusammen angezeigt werden. */
const pageOf = (views: MetricView[], metric: string) =>
  `/messwerte/${views.find((view) => view.metrics.includes(metric))?.id ?? metric}`;

export function Highlights({ views }: { views: MetricView[] }) {
  const query = useQuery({
    queryKey: ["insights"],
    queryFn: () => unwrap(api.GET("/api/insights")),
  });
  if (query.isError) return <ErrorText error={query.error} />;
  const { highlights = [], correlations = [] } = query.data ?? {};
  if (!highlights.length && !correlations.length) return null;
  const rows = [
    ...highlights.map((h) => ({
      key: `${h.metric}-${h.kind}`,
      to: pageOf(views, h.metric),
      text: h.text,
      Icon: h.kind === "unusual" ? TriangleAlert : TrendingUp,
    })),
    ...correlations.map((c) => ({
      key: `${c.first}-${c.second}`,
      to: pageOf(views, c.second),
      text: c.text,
      Icon: TrendingUp,
    })),
  ];
  return (
    <Section title="Hinweise">
      <Card>
        <ul className="divide-y divide-line">
          {rows.map((row) => (
            <li key={row.key}>
              <Link to={row.to} className="flex min-h-13 items-center gap-3 py-2">
                <row.Icon size={18} aria-hidden className="shrink-0 text-ink-2" />
                {row.text}
              </Link>
            </li>
          ))}
        </ul>
        <p className="pt-2 text-[13px] text-ink-2">{DISCLAIMER}</p>
      </Card>
    </Section>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-[13px] text-ink-2">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  );
}

function facts(metric: MetricInfo, data: Schemas["MetricInsights"]): [string, string][] {
  const rows: [string, string][] = Object.entries(data.averages).flatMap(([days, value]) =>
    value === null ? [] : [[`Durchschnitt ${days} Tage`, text(metric, value)]],
  );
  if (data.usual) {
    rows.push([
      "Üblicher Bereich",
      `${format.number(data.usual.low, metric.decimals)} bis ${text(metric, data.usual.high)}`,
    ]);
  }
  if (data.records) {
    const { highest, lowest } = data.records;
    rows.push([`Höchster Wert, ${format.day(highest.day)}`, text(metric, highest.value)]);
    rows.push([`Niedrigster Wert, ${format.day(lowest.day)}`, text(metric, lowest.value)]);
  }
  if (data.regularity_minutes !== null) {
    rows.push(["Einschlafzeit schwankt um", `${format.number(data.regularity_minutes)} Min.`]);
  }
  return rows;
}

export function Assessment({ metric }: { metric: MetricInfo }) {
  const query = useMetricInsights(metric.id);
  if (metric.aggregation === "rings") return null;
  if (query.isError) return <ErrorText error={query.error} />;
  const data = query.data;
  if (!data) return null;
  const rows = facts(metric, data);
  const weekdays = WEEKDAYS.map(
    (_, i) => data.weekdays.find((w) => w.weekday === i)?.value ?? null,
  );
  return (
    <Section title="Einordnung">
      <Card className="space-y-4">
        {data.texts.map((sentence) => (
          <p key={sentence}>{sentence}</p>
        ))}
        {rows.length ? (
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {rows.map(([label, value]) => (
              <Fact key={label} label={label} value={value} />
            ))}
          </dl>
        ) : (
          <p className="text-ink-2">Dafür brauche ich noch etwas mehr Daten.</p>
        )}
        {data.weekdays.length > 0 && (
          <div>
            <h3 className="font-semibold">Nach Wochentag, letzte 12 Wochen</h3>
            <BarChart
              slots={WEEKDAYS.map((day) => ({ key: day, label: day, title: day }))}
              height={150}
              color="var(--axis)"
              label={`${metric.name} je Wochentag`}
              format={(v) => format.number(v, metric.decimals)}
              data={weekdays}
              values={weekdays.map((v) => (v === null ? null : text(metric, v)))}
            />
          </div>
        )}
        <p className="text-[13px] text-ink-2">{DISCLAIMER}</p>
      </Card>
    </Section>
  );
}
