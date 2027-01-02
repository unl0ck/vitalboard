import { browserSupportsWebAuthn, startRegistration } from "@simplewebauthn/browser";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LogOut, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";
import { api, unwrap } from "@/api/client";
import { useConfig, useMe } from "@/api/queries";
import { applyTheme, storedTheme, type Theme } from "@/app/theme";
import { Button, IconButton } from "@/ui/Button";
import { Card, PageTitle, Section } from "@/ui/Card";
import { Dialog } from "@/ui/Dialog";
import { ErrorText, Field } from "@/ui/Field";
import * as format from "@/ui/format";
import { SegmentedControl } from "@/ui/SegmentedControl";

const value = (form: HTMLFormElement, name: string) => String(new FormData(form).get(name) ?? "");

function submit(handler: (form: HTMLFormElement) => void) {
  return (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    handler(event.currentTarget);
  };
}

function Name() {
  const me = useMe();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (display_name: string) => unwrap(api.PATCH("/api/me", { body: { display_name } })),
    onSuccess: (data) => client.setQueryData(["me"], data),
  });
  return (
    <Card>
      <form className="space-y-3" onSubmit={submit((f) => save.mutate(value(f, "name")))}>
        <Field label="Dein Name" name="name" defaultValue={me.data?.display_name} required />
        <p className="text-[13px] text-ink-2">Benutzername: {me.data?.username}</p>
        <ErrorText error={save.error} />
        <Button type="submit" disabled={save.isPending}>
          Speichern
        </Button>
        {save.isSuccess && <span className="ml-3 text-good">Gespeichert</span>}
      </form>
    </Card>
  );
}

function Appearance() {
  const [theme, setTheme] = useState<Theme>(storedTheme);
  return (
    <SegmentedControl
      label="Farbschema"
      options={[
        ["system", "Wie Gerät"],
        ["light", "Hell"],
        ["dark", "Dunkel"],
      ]}
      value={theme}
      onChange={(next) => {
        applyTheme(next);
        setTheme(next);
      }}
    />
  );
}

function Password() {
  const client = useQueryClient();
  const minimum = useConfig().data?.min_password_length ?? 8;
  const change = useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      unwrap(api.POST("/api/me/password", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["sessions"] }),
  });
  return (
    <Card>
      <form
        className="space-y-3"
        onSubmit={submit((f) =>
          change.mutate(
            { current_password: value(f, "current"), new_password: value(f, "next") },
            { onSuccess: () => f.reset() },
          ),
        )}
      >
        <Field
          label="Aktuelles Passwort"
          name="current"
          type="password"
          autoComplete="current-password"
          required
        />
        <Field
          label="Neues Passwort"
          name="next"
          type="password"
          autoComplete="new-password"
          minLength={minimum}
          required
        />
        <ErrorText error={change.error} />
        <Button type="submit" disabled={change.isPending}>
          Passwort ändern
        </Button>
        {change.isSuccess && (
          <p className="text-good">Geändert. Alle anderen Geräte wurden abgemeldet.</p>
        )}
      </form>
    </Card>
  );
}

function Passkeys() {
  const config = useConfig();
  const client = useQueryClient();
  const list = useQuery({
    queryKey: ["passkeys"],
    queryFn: () => unwrap(api.GET("/api/me/passkeys")),
  });
  const refresh = () => client.invalidateQueries({ queryKey: ["passkeys"] });
  const add = useMutation({
    mutationFn: async ({ password, name }: { password: string; name: string }) => {
      const flow = await unwrap(api.POST("/api/me/passkeys/options", { body: { password } }));
      const credential = await startRegistration({ optionsJSON: flow.options as never });
      return unwrap(
        api.POST("/api/me/passkeys", {
          body: { flow_id: flow.flow_id, credential: credential as never, name },
        }),
      );
    },
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/me/passkeys/{passkey_id}", { params: { path: { passkey_id: id } } })),
    onSuccess: refresh,
  });
  if (!config.data?.passkeys || !browserSupportsWebAuthn()) {
    return (
      <Card>
        <p className="text-ink-2">
          Passkeys brauchen eine HTTPS-Adresse mit Domain und einen passenden Browser.
        </p>
      </Card>
    );
  }
  return (
    <Card className="space-y-3">
      <ul className="divide-y divide-line">
        {list.data?.map((key) => (
          <li key={key.id} className="flex items-center gap-3">
            <span className="flex-1">
              {key.name}
              <span className="block text-[13px] text-ink-2">
                seit {format.dateTime(key.created_at)}
              </span>
            </span>
            <IconButton label={`${key.name} entfernen`} onClick={() => remove.mutate(key.id)}>
              <Trash2 size={18} aria-hidden />
            </IconButton>
          </li>
        ))}
      </ul>
      <form
        className="space-y-3"
        onSubmit={submit((f) =>
          add.mutate(
            { password: value(f, "password"), name: value(f, "name") },
            { onSuccess: () => f.reset() },
          ),
        )}
      >
        <Field label="Name für den Passkey" name="name" defaultValue="Mein Gerät" required />
        <Field
          label="Passwort zur Bestätigung"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        <ErrorText error={add.error ?? remove.error} />
        <Button type="submit" disabled={add.isPending}>
          Passkey hinzufügen
        </Button>
      </form>
    </Card>
  );
}

function Sessions() {
  const client = useQueryClient();
  const list = useQuery({
    queryKey: ["sessions"],
    queryFn: () => unwrap(api.GET("/api/me/sessions")),
  });
  const end = useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/me/sessions/{session_id}", { params: { path: { session_id: id } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["sessions"] }),
  });
  return (
    <Card>
      <ul className="divide-y divide-line">
        {list.data?.map((session) => (
          <li key={session.id} className="flex min-h-14 items-center gap-3">
            <span className="min-w-0 flex-1">
              <span className="block truncate">{session.user_agent || "Unbekanntes Gerät"}</span>
              <span className="text-[13px] text-ink-2">
                zuletzt {format.dateTime(session.last_seen_at)}
              </span>
            </span>
            {session.current ? (
              <span className="text-[13px] text-ink-2">Dieses Gerät</span>
            ) : (
              <Button onClick={() => end.mutate(session.id)}>Beenden</Button>
            )}
          </li>
        ))}
      </ul>
      <ErrorText error={end.error} />
    </Card>
  );
}

function DeleteData() {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const remove = useMutation({
    mutationFn: (password: string) =>
      unwrap(api.POST("/api/me/health-data/delete", { body: { password } })),
    onSuccess: async () => {
      await client.invalidateQueries();
      setOpen(false);
    },
  });
  return (
    <>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Alle Gesundheitsdaten löschen
      </Button>
      {open && (
        <Dialog title="Wirklich löschen?" onClose={() => setOpen(false)}>
          <form className="space-y-3" onSubmit={submit((f) => remove.mutate(value(f, "pw")))}>
            <p>Alle Messwerte, Trainings und Importe werden endgültig gelöscht.</p>
            <Field
              label="Passwort"
              name="pw"
              type="password"
              autoComplete="current-password"
              required
            />
            <ErrorText error={remove.error} />
            <Button type="submit" variant="danger" disabled={remove.isPending}>
              Endgültig löschen
            </Button>
          </form>
        </Dialog>
      )}
    </>
  );
}

export function Profile() {
  const me = useMe();
  const client = useQueryClient();
  const navigate = useNavigate();
  const logout = useMutation({
    mutationFn: () => unwrap(api.POST("/api/auth/logout")),
    onSuccess: () => {
      client.clear();
      void navigate("/anmelden", { replace: true });
    },
  });
  return (
    <>
      <PageTitle>Profil</PageTitle>
      {me.data?.is_admin && (
        <Link to="/nutzer" className="inline-block underline md:hidden">
          Nutzer verwalten
        </Link>
      )}
      <Name />
      <Section title="Darstellung">
        <Appearance />
      </Section>
      <Section title="Passkeys">
        <Passkeys />
      </Section>
      <Section title="Passwort">
        <Password />
      </Section>
      <Section title="Angemeldete Geräte">
        <Sessions />
      </Section>
      <Section title="Meine Daten">
        <DeleteData />
      </Section>
      <Button onClick={() => logout.mutate()} className="w-full">
        <LogOut size={18} aria-hidden /> Abmelden
      </Button>
    </>
  );
}
