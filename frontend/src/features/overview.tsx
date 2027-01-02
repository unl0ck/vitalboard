import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Check, Pencil } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { api, unwrap } from "@/api/client";
import { useCatalog, useMe, useOverview } from "@/api/queries";
import { MetricCard, ViewIcon } from "@/metrics/MetricCard";
import { resolveViews } from "@/metrics/resolve";
import { Button, IconButton } from "@/ui/Button";
import { Card, PageTitle } from "@/ui/Card";
import { ErrorText } from "@/ui/Field";
import * as format from "@/ui/format";
import { EmptyState, ErrorState, Skeleton } from "@/ui/states";
import { Highlights } from "./insights";

const DEFAULT = ["activity_rings", "steps", "sleep", "heart_rate", "body_mass"];

export function usePinned() {
  const me = useMe();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (pinned: string[]) =>
      unwrap(api.PATCH("/api/me", { body: { preferences: { pinned } } })),
    onSuccess: (data) => client.setQueryData(["me"], data),
  });
  return { pinned: me.data?.preferences.pinned ?? null, save };
}

export function Overview() {
  const catalog = useCatalog();
  const overview = useOverview();
  const { pinned, save } = usePinned();
  const [editing, setEditing] = useState(false);

  const error = catalog.error ?? overview.error;
  if (error) return <ErrorState error={error} retry={() => void overview.refetch()} />;
  if (!catalog.data || !overview.data) return <Skeleton className="h-64" />;

  const views = resolveViews(catalog.data, overview.data.metrics);
  const order = pinned ?? DEFAULT;
  const shown = order.flatMap((id) => views.find((v) => v.view.id === id && v.data.length) ?? []);
  const { today, last_import_at: imported } = overview.data;

  const move = (id: string, step: number) => {
    const next = [...order];
    const from = next.indexOf(id);
    // Nur an sichtbaren Nachbarn vorbei.
    const neighbour = shown[shown.findIndex((v) => v.view.id === id) + step]?.view.id;
    const to = neighbour ? next.indexOf(neighbour) : -1;
    if (from < 0 || to < 0) return;
    next.splice(from, 1);
    next.splice(to, 0, id);
    save.mutate(next);
  };

  if (!overview.data.metrics.length) {
    return (
      <>
        <PageTitle>Übersicht</PageTitle>
        <EmptyState title="Noch keine Daten">
          <p>
            Öffne auf dem iPhone die App „Health“, tippe auf dein Profilbild und wähle „Alle
            Gesundheitsdaten exportieren“. Die Datei lädst du hier hoch.
          </p>
          <Link to="/daten">
            <Button variant="primary">Datei hochladen</Button>
          </Link>
        </EmptyState>
      </>
    );
  }

  return (
    <>
      <PageTitle
        aside={
          <Button onClick={() => setEditing(!editing)}>
            {editing ? <Check size={18} aria-hidden /> : <Pencil size={18} aria-hidden />}
            {editing ? "Fertig" : "Anordnen"}
          </Button>
        }
      >
        Übersicht
      </PageTitle>
      {imported && (
        <p className="text-[13px] text-ink-2">Letzter Import: {format.dateTime(imported)}</p>
      )}
      <ErrorText error={save.error} />
      {editing ? (
        <Card>
          <ul className="divide-y divide-line">
            {shown.map((resolved, i) => (
              <li key={resolved.view.id} className="flex items-center gap-2 py-1">
                <ViewIcon resolved={resolved} />
                <span className="flex-1">{resolved.name}</span>
                <IconButton
                  label={`${resolved.name} nach oben`}
                  disabled={i === 0 || save.isPending}
                  onClick={() => move(resolved.view.id, -1)}
                >
                  <ArrowUp size={18} aria-hidden />
                </IconButton>
                <IconButton
                  label={`${resolved.name} nach unten`}
                  disabled={i === shown.length - 1 || save.isPending}
                  onClick={() => move(resolved.view.id, 1)}
                >
                  <ArrowDown size={18} aria-hidden />
                </IconButton>
              </li>
            ))}
          </ul>
          <p className="pt-3 text-[13px] text-ink-2">
            Weitere Karten heftest du auf der Seite der jeweiligen Messgröße an.
          </p>
        </Card>
      ) : shown.length ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((resolved) => (
            <MetricCard key={resolved.view.id} resolved={resolved} today={today} />
          ))}
        </div>
      ) : (
        <EmptyState title="Nichts angeheftet">
          <Link to="/entdecken" className="underline">
            Messgrößen entdecken
          </Link>
        </EmptyState>
      )}
      {!editing && <Highlights views={views.map((resolved) => resolved.view)} />}
    </>
  );
}
