import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Smartphone, Trash2 } from "lucide-react";
import qrcode from "qrcode-generator";
import { type FormEvent, useState } from "react";
import { api, type Schemas, unwrap } from "@/api/client";
import { Button, IconButton } from "@/ui/Button";
import { Card, Section } from "@/ui/Card";
import { Dialog } from "@/ui/Dialog";
import { ErrorText, Field } from "@/ui/Field";
import * as format from "@/ui/format";

const KINDS: Record<string, string> = {
  freereps: "iPhone",
  health_connect: "Android",
};

function QrCode({ text }: { text: string }) {
  const code = qrcode(0, "M");
  code.addData(text);
  code.make();
  const size = code.getModuleCount();
  const dark = [];
  for (let row = 0; row < size; row++) {
    for (let column = 0; column < size; column++) {
      if (code.isDark(row, column)) dark.push(`M${column + 4},${row + 4}h1v1h-1z`);
    }
  }
  // Immer dunkel auf hell, mit Rand: Sonst erkennt die Kamera nichts.
  return (
    <svg
      viewBox={`0 0 ${size + 8} ${size + 8}`}
      className="mx-auto w-full max-w-64"
      role="img"
      aria-label="QR-Code zum Koppeln"
    >
      <rect width={size + 8} height={size + 8} fill="#ffffff" />
      <path d={dark.join("")} fill="#000000" />
    </svg>
  );
}

function Copyable({ label, value }: { label: string; value: string }) {
  return <Field label={label} value={value} readOnly onFocus={(event) => event.target.select()} />;
}

const read = (event: FormEvent<HTMLFormElement>, name: string) =>
  String(new FormData(event.currentTarget).get(name) ?? "");

function PasswordField() {
  return (
    <Field
      label="Dein Passwort zur Bestätigung"
      name="password"
      type="password"
      autoComplete="current-password"
      required
    />
  );
}

function Android({ onClose }: { onClose: () => void }) {
  const pair = useMutation({
    mutationFn: (password: string) =>
      unwrap(api.POST("/api/me/apps/pairing", { body: { password } })),
  });
  const secure = window.location.protocol === "https:";
  return (
    <Dialog title="HealthLog Sync koppeln" onClose={onClose}>
      <div className="space-y-3">
        {!secure && (
          <p className="text-bad">
            Die App verbindet sich nur über HTTPS. Über diese Adresse wird das Koppeln nicht
            klappen.
          </p>
        )}
        {pair.data ? (
          <>
            <p>Öffne HealthLog Sync und scanne den Code. Er gilt zehn Minuten.</p>
            <QrCode text={pair.data.link} />
            <Copyable label="Server" value={window.location.origin} />
            <Copyable label="Code" value={pair.data.code} />
          </>
        ) : (
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              pair.mutate(read(event, "password"));
            }}
          >
            <PasswordField />
            <ErrorText error={pair.error} />
            <Button type="submit" variant="primary" disabled={pair.isPending}>
              Code anzeigen
            </Button>
          </form>
        )}
      </div>
    </Dialog>
  );
}

function ExportApp({ onClose }: { onClose: () => void }) {
  const client = useQueryClient();
  const create = useMutation({
    mutationFn: (body: Schemas["TokenIn"]) => unwrap(api.POST("/api/me/apps/token", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["apps"] }),
  });
  return (
    <Dialog title="Health Auto Export" onClose={onClose}>
      {create.data ? (
        <div className="space-y-3">
          <p>
            Lege in der App eine Automation „REST API“ im Format JSON an. Der Schlüssel wird nur
            jetzt angezeigt.
          </p>
          <Copyable label="URL" value={create.data.url} />
          <Copyable label="Header „Authorization“" value={`Bearer ${create.data.token}`} />
          <p className="text-[13px] text-ink-2">
            Bei Messwerten die Zusammenfassung auf Stunden stellen, beim Schlaf „Summarize Data“
            ausschalten.
          </p>
        </div>
      ) : (
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            create.mutate({ name: read(event, "name"), password: read(event, "password") });
          }}
        >
          <Field label="Name" name="name" defaultValue="Health Auto Export" required />
          <PasswordField />
          <ErrorText error={create.error} />
          <Button type="submit" variant="primary" disabled={create.isPending}>
            Schlüssel erstellen
          </Button>
        </form>
      )}
    </Dialog>
  );
}

export function ConnectedApps() {
  const client = useQueryClient();
  const [open, setOpen] = useState<"android" | "export" | null>(null);
  const apps = useQuery({
    queryKey: ["apps"],
    queryFn: () => unwrap(api.GET("/api/me/apps")),
    // Nach dem Scannen soll das neue Gerät von selbst erscheinen.
    refetchInterval: open === "android" ? 3000 : false,
  });
  const remove = useMutation({
    mutationFn: (app_id: string) =>
      unwrap(api.DELETE("/api/me/apps/{app_id}", { params: { path: { app_id } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["apps"] }),
  });
  return (
    <Section title="Verbundene Apps">
      <Card className="space-y-3">
        <ul className="divide-y divide-line">
          {apps.data?.map((app) => (
            <li key={app.id} className="flex min-h-14 items-center gap-3">
              <Smartphone size={18} aria-hidden className="text-ink-2" />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-semibold">{app.name}</span>
                <span className="text-[13px] text-ink-2">
                  {KINDS[app.scope] ?? app.scope},{" "}
                  {app.last_used_at
                    ? `zuletzt ${format.dateTime(app.last_used_at)}`
                    : "noch nie abgeglichen"}
                </span>
              </span>
              <IconButton label={`${app.name} trennen`} onClick={() => remove.mutate(app.id)}>
                <Trash2 size={18} aria-hidden />
              </IconButton>
            </li>
          ))}
        </ul>
        <ErrorText error={apps.error ?? remove.error} />
        <p className="text-ink-2">
          iPhone mit FreeReps: In der App diese Adresse eintragen und anmelden:{" "}
          <span className="break-all text-ink">{window.location.origin}</span>
        </p>
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => setOpen("android")}>Android koppeln</Button>
          <Button onClick={() => setOpen("export")}>Health Auto Export</Button>
        </div>
      </Card>
      {open === "android" && <Android onClose={() => setOpen(null)} />}
      {open === "export" && <ExportApp onClose={() => setOpen(null)} />}
    </Section>
  );
}
