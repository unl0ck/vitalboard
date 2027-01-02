import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Pin, PinOff, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, unwrap } from "@/api/client";
import { type Range, seriesQuery, useCatalog, useOverview } from "@/api/queries";
import { DefaultChart, text } from "@/metrics/defaults";
import { ViewIcon } from "@/metrics/MetricCard";
import { resolveViews } from "@/metrics/resolve";
import type { MetricInfo, Series } from "@/metrics/types";
import { Button, IconButton } from "@/ui/Button";
import { Card, PageTitle, Section } from "@/ui/Card";
import { Delta } from "@/ui/Delta";
import { Dialog } from "@/ui/Dialog";
import { ErrorText, Field } from "@/ui/Field";
import * as format from "@/ui/format";
import { SegmentedControl } from "@/ui/SegmentedControl";
import { EmptyState, ErrorState, Skeleton } from "@/ui/states";
import { Assessment, useMetricInsights } from "./insights";
import { usePinned } from "./overview";

const RANGES = [
  ["day", "Tag"],
  ["week", "Woche"],
  ["month", "Monat"],
  ["half_year", "6 Monate"],
  ["year", "Jahr"],
] as const;
const KIND = { total: "Summe", latest: "Zuletzt", average: "Durchschnitt" } as Record<
  string,
  string
>;

function Summary({ metrics, series }: { metrics: MetricInfo[]; series: Series[] }) {
  const metric = metrics[0] as MetricInfo;
  const [first, second] = series;
  const summary = first?.summary;
  if (!first || !summary) return <p className="text-ink-2">Keine Daten in diesem Zeitraum.</p>;
  const value = second?.summary
    ? `${format.number(summary.value)}/${format.number(second.summary.value)} ${metric.unit}`
    : text(metric, summary.value);
  const change = first.previous_value === null ? null : summary.value - first.previous_value;
  return (
    <div>
      <p className="text-[13px] text-ink-2">
        {KIND[summary.kind]}, {format.day(first.first)}
        {first.first !== first.last && ` bis ${format.day(first.last)}`}
      </p>
      <p className="font-semibold text-[34px] leading-tight sm:text-[48px]">{value}</p>
      {change !== null && !second && (
        <p className="text-[13px]">
          <Delta
            change={Number(change.toFixed(metric.decimals))}
            higherIsBetter={metric.higher_is_better}
            text={`${text(metric, Math.abs(change))} zum Zeitraum davor`}
          />
        </p>
      )}
    </div>
  );
}

function EntryDialog({ metrics, onClose }: { metrics: MetricInfo[]; onClose: () => void }) {
  const client = useQueryClient();
  const pressure = metrics.length === 2;
  const [now] = useState(() => {
    const date = new Date();
    return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  });
  const save = useMutation({
    mutationFn: (form: FormData) => {
      const at = String(form.get("at"));
      const value = (name: string) => Number(String(form.get(name)).replace(",", "."));
      return pressure
        ? unwrap(
            api.POST("/api/blood-pressure", {
              body: { at, systolic: value("value"), diastolic: value("second") },
            }),
          )
        : unwrap(
            api.POST("/api/metrics/{metric_id}/entries", {
              params: { path: { metric_id: (metrics[0] as MetricInfo).id } },
              body: { at, value: value("value") },
            }),
          );
    },
    onSuccess: async () => {
      await client.invalidateQueries();
      onClose();
    },
  });
  const metric = metrics[0] as MetricInfo;
  return (
    <Dialog title="Wert eintragen" onClose={onClose}>
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(new FormData(event.currentTarget));
        }}
      >
        <Field label="Zeitpunkt" name="at" type="datetime-local" defaultValue={now} required />
        <Field
          label={pressure ? "Systolisch (oberer Wert)" : `Wert in ${metric.unit}`}
          name="value"
          inputMode="decimal"
          pattern="[0-9]+([.,][0-9]+)?"
          required
        />
        {pressure && (
          <Field
            label="Diastolisch (unterer Wert)"
            name="second"
            inputMode="decimal"
            pattern="[0-9]+([.,][0-9]+)?"
            required
          />
        )}
        <ErrorText error={save.error} />
        <Button type="submit" variant="primary" className="w-full" disabled={save.isPending}>
          Speichern
        </Button>
      </form>
    </Dialog>
  );
}

function Entries({ metric }: { metric: MetricInfo }) {
  const client = useQueryClient();
  const entries = useQuery({
    queryKey: ["entries", metric.id],
    queryFn: () =>
      unwrap(
        api.GET("/api/metrics/{metric_id}/entries", {
          params: { path: { metric_id: metric.id }, query: { limit: 10 } },
        }),
      ),
  });
  const remove = useMutation({
    mutationFn: (entry: { at: string; value: number }) =>
      unwrap(
        api.DELETE("/api/metrics/{metric_id}/entries", {
          params: { path: { metric_id: metric.id }, query: entry },
        }),
      ),
    onSuccess: () => client.invalidateQueries(),
  });
  if (!entries.data?.length || metric.aggregation === "sleep") return null;
  return (
    <Section title={`Letzte Einträge: ${metric.name}`}>
      <Card>
        <ul className="divide-y divide-line">
          {entries.data.map((entry) => (
            <li
              key={`${entry.start}-${entry.source}-${entry.value}`}
              className="flex min-h-11 items-center gap-3"
            >
              <span className="font-semibold">{text(metric, entry.value)}</span>
              <span className="flex-1 text-right text-[13px] text-ink-2">
                {format.dateTime(entry.start)}, {entry.source}
              </span>
              {entry.manual && (
                <IconButton
                  label="Eintrag löschen"
                  onClick={() => remove.mutate({ at: entry.start, value: entry.value })}
                >
                  <Trash2 size={18} aria-hidden />
                </IconButton>
              )}
            </li>
          ))}
        </ul>
        <ErrorText error={remove.error} />
      </Card>
    </Section>
  );
}

function Explanation({ metric }: { metric: MetricInfo }) {
  const { what, how, ranges, source_name: source, source_url: url } = metric.explanation;
  const limit = (low: number | null, high: number | null) =>
    low === null
      ? `unter ${format.number(high ?? 0)}`
      : high === null
        ? `ab ${format.number(low)}`
        : `${format.number(low)} bis ${format.number(high)}`;
  return (
    <Section title="Erklärung">
      <Card className="space-y-3">
        <p>{what}</p>
        <p className="text-ink-2">{how}</p>
        {ranges.length > 0 && (
          <>
            <ul>
              {ranges.map((range) => (
                <li key={range.label} className="flex justify-between gap-3">
                  <span>{range.label}</span>
                  <span className="text-ink-2">
                    {limit(range.low, range.high)} {metric.unit}
                  </span>
                </li>
              ))}
            </ul>
            <p className="text-[13px] text-ink-2">Orientierung, keine Diagnose.</p>
          </>
        )}
        {url && (
          <a
            href={url}
            target="_blank"
            rel="noreferrer"
            className="inline-block text-[13px] underline"
          >
            Quelle: {source}
          </a>
        )}
      </Card>
    </Section>
  );
}

export function MetricPage() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const range = (RANGES.find(([key]) => key === params.get("zeitraum"))?.[0] ?? "week") as Range;
  const end = params.get("bis") ?? undefined;
  const catalog = useCatalog();
  const overview = useOverview();
  const { pinned, save } = usePinned();
  const [adding, setAdding] = useState(false);
  const single = catalog.data?.find((metric) => metric.id === id);
  const insights = useMetricInsights(single?.id);

  const resolved = catalog.data
    ? resolveViews(catalog.data, overview.data?.metrics ?? []).find((v) => v.view.id === id)
    : undefined;
  const queries = useQueries({
    queries: (resolved?.view.metrics ?? []).map((metric) => seriesQuery(metric, range, end)),
  });

  const error = catalog.error ?? queries.find((q) => q.error)?.error;
  if (error)
    return <ErrorState error={error} retry={() => Promise.all(queries.map((q) => q.refetch()))} />;
  if (!catalog.data) return <Skeleton className="h-64" />;
  if (!resolved) {
    return (
      <EmptyState title="Diese Messgröße gibt es nicht">
        <Link to="/entdecken" className="underline">
          Alle Messgrößen
        </Link>
      </EmptyState>
    );
  }

  const { view, metrics, name } = resolved;
  const series = queries.flatMap((q) => q.data ?? []);
  const ready = series.length === view.metrics.length;
  const first = series[0];
  const order = pinned ?? ["activity_rings", "steps", "sleep", "heart_rate", "body_mass"];
  const isPinned = order.includes(view.id);
  const Chart = view.Chart ?? DefaultChart;
  const daily = range === "week" || range === "month";
  const usual = daily ? (insights.data?.usual ?? undefined) : undefined;
  const go = (next: Range, nextEnd?: string | null) =>
    setParams({ zeitraum: next, ...(nextEnd ? { bis: nextEnd } : {}) }, { replace: true });

  return (
    <>
      <PageTitle
        aside={
          <div className="flex">
            <IconButton
              label={isPinned ? "Von der Übersicht lösen" : "An die Übersicht heften"}
              aria-pressed={isPinned}
              onClick={() =>
                save.mutate(isPinned ? order.filter((i) => i !== view.id) : [...order, view.id])
              }
            >
              {isPinned ? <PinOff size={20} aria-hidden /> : <Pin size={20} aria-hidden />}
            </IconButton>
            {metrics[0]?.manual && (
              <IconButton label="Wert eintragen" onClick={() => setAdding(true)}>
                <Plus size={20} aria-hidden />
              </IconButton>
            )}
          </div>
        }
      >
        <span className="flex items-center gap-2">
          <ViewIcon resolved={resolved} size={26} />
          {name}
        </span>
      </PageTitle>
      <ErrorText error={save.error} />
      <SegmentedControl
        label="Zeitraum"
        options={RANGES}
        value={range}
        onChange={(value) => go(value, end)}
      />
      {ready && first ? (
        <Card
          className={`space-y-3 ${queries.some((q) => q.isPlaceholderData) ? "opacity-50" : ""}`}
        >
          <div className="flex items-start justify-between gap-2">
            <Summary metrics={metrics} series={series} />
            <div className="flex">
              <IconButton label="Früher" onClick={() => go(range, first.previous_end)}>
                <ChevronLeft size={20} aria-hidden />
              </IconButton>
              <IconButton
                label="Später"
                disabled={!first.next_end}
                onClick={() => go(range, first.next_end)}
              >
                <ChevronRight size={20} aria-hidden />
              </IconButton>
            </div>
          </div>
          {/* Ein neuer Zeitraum beginnt ohne Auswahl. */}
          <Chart
            key={`${first.range}-${first.last}`}
            metrics={metrics}
            series={series}
            usual={usual}
          />
          {usual && view.Chart === undefined && (
            <p className="text-[13px] text-ink-2">Graues Band: dein üblicher Bereich.</p>
          )}
          {view.Extra && <view.Extra metrics={metrics} series={series} />}
        </Card>
      ) : (
        <Skeleton className="h-80" />
      )}
      {metrics.map((metric) => (
        <Assessment key={metric.id} metric={metric} />
      ))}
      <Explanation metric={metrics[0] as MetricInfo} />
      {metrics.map((metric) => (
        <Entries key={metric.id} metric={metric} />
      ))}
      {adding && <EntryDialog metrics={metrics} onClose={() => setAdding(false)} />}
    </>
  );
}
