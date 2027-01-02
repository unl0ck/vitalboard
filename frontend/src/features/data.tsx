import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type Schemas, unwrap } from "@/api/client";
import { Button } from "@/ui/Button";
import { Card, PageTitle, Section } from "@/ui/Card";
import { ErrorText } from "@/ui/Field";
import * as format from "@/ui/format";
import { ErrorState, Skeleton } from "@/ui/states";
import { ConnectedApps } from "./apps";
import { upload } from "./upload";

type Import = Schemas["ImportOut"];
const ACTIVE = ["queued", "running"];

function Bar({ share, label }: { share: number; label: string }) {
  return (
    <div className="space-y-1">
      <p className="text-[13px] text-ink-2">{label}</p>
      <progress aria-label={label} value={share} max={1} className="h-2 w-full" />
    </div>
  );
}

export function describe(result: Record<string, unknown>): string {
  const count = (key: string) => Number(result[key] ?? 0);
  const skipped = Object.keys((result.skipped_types ?? {}) as object).length;
  return [
    `${format.number(count("added"))} neue Werte`,
    count("workouts") ? `${format.number(count("workouts"))} neue Trainings` : null,
    skipped ? `${skipped} Datenarten nicht unterstützt` : null,
    count("invalid") ? `${format.number(count("invalid"))} fehlerhafte Einträge` : null,
  ]
    .filter(Boolean)
    .join(", ");
}

function Row({ job }: { job: Import }) {
  return (
    <li className="space-y-1 py-2">
      <div className="flex justify-between gap-3">
        <span className="min-w-0 truncate font-semibold">{job.filename}</span>
        <span className="shrink-0 text-[13px] text-ink-2">{format.dateTime(job.created_at)}</span>
      </div>
      {job.status === "queued" && <p className="text-ink-2">Wartet auf die Verarbeitung</p>}
      {job.status === "running" && <Bar share={job.progress / 100} label="Wird eingelesen" />}
      {job.status === "done" && <p className="text-ink-2">{describe(job.result)}</p>}
      {job.status === "failed" && <p className="text-bad">{job.error}</p>}
    </li>
  );
}

export function Data() {
  const client = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [sent, setSent] = useState(0);
  const [over, setOver] = useState(false);

  const imports = useQuery({
    queryKey: ["imports"],
    queryFn: () => unwrap(api.GET("/api/imports")),
    refetchInterval: (query) =>
      query.state.data?.some((job) => ACTIVE.includes(job.status)) ? 1000 : false,
  });
  const send = useMutation({
    mutationFn: (file: File) => upload(file, setSent),
    onSuccess: () => client.invalidateQueries({ queryKey: ["imports"] }),
    onSettled: () => setSent(0),
  });
  const busy = send.isPending || !!imports.data?.some((job) => ACTIVE.includes(job.status));

  // Nach dem Import sind alle Diagramme veraltet.
  const wasBusy = useRef(false);
  useEffect(() => {
    if (wasBusy.current && !busy) void client.invalidateQueries();
    wasBusy.current = busy;
  }, [busy, client]);

  const pick = (files: FileList | null) => {
    const file = files?.[0];
    if (file && !busy) send.mutate(file);
    if (input.current) input.current.value = "";
  };

  return (
    <>
      <PageTitle>Daten</PageTitle>
      <Section title="Hochladen">
        <Card className={over ? "bg-grid" : ""}>
          {/* biome-ignore lint/a11y/noStaticElementInteractions: Ziehen ist nur eine Abkürzung zum Knopf */}
          <div
            className="flex flex-col items-center gap-3 py-4 text-center"
            onDragOver={(event) => {
              event.preventDefault();
              setOver(true);
            }}
            onDragLeave={() => setOver(false)}
            onDrop={(event) => {
              event.preventDefault();
              setOver(false);
              pick(event.dataTransfer.files);
            }}
          >
            <Button variant="primary" disabled={busy} onClick={() => input.current?.click()}>
              <Upload size={18} aria-hidden /> Datei auswählen
            </Button>
            <input
              ref={input}
              type="file"
              aria-label="Exportdatei"
              accept=".zip,.xml,.csv,.json"
              className="sr-only"
              tabIndex={-1}
              onChange={(event) => pick(event.target.files)}
            />
            <p className="text-ink-2">
              export.zip aus Apple Health, export.xml, CSV oder FHIR (JSON). Du kannst die Datei
              auch hierher ziehen.
            </p>
          </div>
          {send.isPending && <Bar share={sent} label="Wird hochgeladen" />}
          <ErrorText error={send.error} />
        </Card>
      </Section>
      <Section title="So exportierst du auf dem iPhone">
        <Card>
          <ol className="list-decimal space-y-1 pl-5">
            <li>Öffne die App „Health“.</li>
            <li>Tippe oben auf dein Profilbild.</li>
            <li>Wähle „Alle Gesundheitsdaten exportieren“. Das kann einige Minuten dauern.</li>
            <li>Speichere die Datei in „Dateien“ und lade sie hier hoch.</li>
          </ol>
        </Card>
      </Section>
      <ConnectedApps />
      <Section title="Letzte Importe">
        {imports.isError ? (
          <ErrorState error={imports.error} retry={() => void imports.refetch()} />
        ) : !imports.data ? (
          <Skeleton />
        ) : (
          <Card>
            <ul className="divide-y divide-line">
              {imports.data.map((job) => (
                <Row key={job.id} job={job} />
              ))}
            </ul>
            {!imports.data.length && <p className="text-ink-2">Noch nichts hochgeladen.</p>}
          </Card>
        )}
      </Section>
      <Section title="Mitnehmen">
        <Card className="flex flex-col items-start">
          <a
            href="/api/export/csv"
            download
            className="inline-flex min-h-11 items-center gap-2 underline"
          >
            <Download size={18} aria-hidden /> Alle Messwerte als CSV herunterladen
          </a>
          <a
            href="/api/export/fhir"
            download
            className="inline-flex min-h-11 items-center gap-2 underline"
          >
            <Download size={18} aria-hidden /> Als FHIR-Datei für Arztpraxis oder andere Apps
          </a>
          <p className="text-[13px] text-ink-2">
            FHIR enthält Tageswerte der Messgrößen mit Standard-Code (LOINC), nicht alle.
          </p>
        </Card>
      </Section>
    </>
  );
}
