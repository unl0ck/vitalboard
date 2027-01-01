import { ChevronRight, Search } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { useCatalog, useOverview } from "@/api/queries";
import { CATEGORIES } from "@/metrics/categories";
import { latestText, ViewIcon } from "@/metrics/MetricCard";
import { resolveViews } from "@/metrics/resolve";
import type { Category } from "@/metrics/types";
import { Card, PageTitle } from "@/ui/Card";
import * as format from "@/ui/format";
import { ErrorState, Skeleton } from "@/ui/states";

export function Discover() {
  const { category } = useParams() as { category?: Category };
  const catalog = useCatalog();
  const overview = useOverview();
  const [search, setSearch] = useState("");

  const error = catalog.error ?? overview.error;
  if (error) return <ErrorState error={error} retry={() => void overview.refetch()} />;
  if (!catalog.data || !overview.data) return <Skeleton className="h-64" />;

  const needle = search.trim().toLowerCase();
  const views = resolveViews(catalog.data, overview.data.metrics)
    .filter((v) => !category || v.metrics[0]?.category === category)
    .filter((v) => v.name.toLowerCase().includes(needle))
    .sort(
      (a, b) => Number(!a.data.length) - Number(!b.data.length) || a.name.localeCompare(b.name),
    );
  const title = category ? (CATEGORIES[category]?.name ?? "Entdecken") : "Entdecken";

  return (
    <>
      <PageTitle>{title}</PageTitle>
      <label className="flex items-center gap-2 rounded-xl border border-line bg-surface px-3">
        <Search size={18} aria-hidden className="text-ink-2" />
        <span className="sr-only">Messgröße suchen</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Messgröße suchen"
          className="min-h-11 w-full bg-transparent"
        />
      </label>
      {!category && !needle && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {Object.entries(CATEGORIES).map(([key, value]) => (
            <li key={key}>
              <Link to={`/entdecken/${key}`}>
                <Card className="flex items-center gap-2">
                  <value.icon size={20} aria-hidden style={{ color: value.color }} />
                  <span className="font-semibold">{value.name}</span>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Card>
        <ul className="divide-y divide-line">
          {views.map((resolved) => (
            <li key={resolved.view.id}>
              <Link
                to={`/messwerte/${resolved.view.id}`}
                className="flex min-h-13 items-center gap-3"
              >
                <ViewIcon resolved={resolved} />
                <span className="flex-1">{resolved.name}</span>
                <span className="text-right text-[13px] text-ink-2">
                  {resolved.data[0]
                    ? `${latestText(resolved)}, ${format.day(resolved.data[0].latest.day, overview.data.today)}`
                    : "keine Daten"}
                </span>
                <ChevronRight size={16} aria-hidden className="text-ink-2" />
              </Link>
            </li>
          ))}
        </ul>
        {!views.length && <p className="py-3 text-ink-2">Nichts gefunden.</p>}
      </Card>
    </>
  );
}
