import { browserSupportsWebAuthn, startAuthentication } from "@simplewebauthn/browser";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { api, unwrap } from "@/api/client";
import { useConfig } from "@/api/queries";
import { Button } from "@/ui/Button";
import { Card } from "@/ui/Card";
import { ErrorText, Field } from "@/ui/Field";
import { Skeleton } from "@/ui/states";
import { safeTarget } from "./target";

function Shell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-4 p-4">
      <h1 className="text-center font-semibold text-[28px]">{title}</h1>
      <Card className="space-y-4">{children}</Card>
    </main>
  );
}

const field = (event: FormEvent<HTMLFormElement>, name: string) =>
  String(new FormData(event.currentTarget).get(name) ?? "");

function Setup() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const create = useMutation({
    mutationFn: (body: { username: string; display_name: string; password: string }) =>
      unwrap(api.POST("/api/auth/setup", { body })),
    onSuccess: () => {
      client.clear();
      void navigate("/", { replace: true });
    },
  });
  return (
    <Shell title="Willkommen">
      <p className="text-ink-2">Lege das erste Konto an. Es verwaltet die weiteren Nutzer.</p>
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          create.mutate({
            display_name: field(event, "display_name"),
            username: field(event, "username"),
            password: field(event, "password"),
          });
        }}
      >
        <NewAccountFields />
        <PasswordInput />
        <ErrorText error={create.error} />
        <Button type="submit" variant="primary" className="w-full" disabled={create.isPending}>
          Konto anlegen
        </Button>
      </form>
    </Shell>
  );
}

function NewAccountFields() {
  return (
    <>
      <Field label="Dein Name" name="display_name" autoComplete="name" required />
      <Field
        label="Benutzername"
        name="username"
        autoComplete="username"
        pattern="[a-zA-Z0-9][a-zA-Z0-9._\-]{1,39}"
        hint="2 bis 40 Zeichen: Buchstaben, Ziffern, Punkt, Strich"
        required
      />
    </>
  );
}

function PasswordInput() {
  const minimum = useConfig().data?.min_password_length ?? 8;
  return (
    <Field
      label="Passwort"
      name="password"
      type="password"
      autoComplete="new-password"
      minLength={minimum}
      hint={`Mindestens ${minimum} Zeichen. Ein Satz ist besser als Sonderzeichen.`}
      required
    />
  );
}

export function Login() {
  const config = useConfig();
  const navigate = useNavigate();
  const client = useQueryClient();
  const [params] = useSearchParams();
  const done = () => {
    client.clear();
    void navigate(safeTarget(params.get("weiter")), { replace: true });
  };

  const password = useMutation({
    mutationFn: (body: { username: string; password: string }) =>
      unwrap(api.POST("/api/auth/login", { body })),
    onSuccess: done,
  });
  const passkey = useMutation({
    mutationFn: async () => {
      const flow = await unwrap(api.POST("/api/auth/passkey/options"));
      const credential = await startAuthentication({ optionsJSON: flow.options as never });
      return unwrap(
        api.POST("/api/auth/passkey/login", {
          body: { flow_id: flow.flow_id, credential: credential as never },
        }),
      );
    },
    onSuccess: done,
  });

  if (config.data?.setup) return <Setup />;

  return (
    <Shell title="Vitalboard">
      {config.data?.passkeys && browserSupportsWebAuthn() && (
        <>
          <Button variant="primary" className="w-full" onClick={() => passkey.mutate()}>
            <KeyRound size={18} aria-hidden /> Mit Passkey anmelden
          </Button>
          <ErrorText error={passkey.error} />
          <p className="text-center text-[13px] text-ink-2">oder</p>
        </>
      )}
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          password.mutate({
            username: field(event, "username"),
            password: field(event, "password"),
          });
        }}
      >
        <Field label="Benutzername" name="username" autoComplete="username webauthn" required />
        <Field
          label="Passwort"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        <ErrorText error={password.error} />
        <Button type="submit" className="w-full" disabled={password.isPending}>
          Anmelden
        </Button>
      </form>
    </Shell>
  );
}

export function Invite() {
  const navigate = useNavigate();
  const client = useQueryClient();
  // Das Token verschwindet sofort aus der Adresszeile und dem Verlauf.
  const [token] = useState(() => {
    const value = window.location.hash.slice(1);
    window.history.replaceState(null, "", window.location.pathname);
    return value;
  });
  const info = useQuery({
    queryKey: ["invite"],
    queryFn: () => unwrap(api.POST("/api/auth/invite", { body: { token } })),
    retry: false,
    gcTime: 0,
  });
  const accept = useMutation({
    mutationFn: (body: {
      token: string;
      password: string;
      username?: string;
      display_name?: string;
    }) => unwrap(api.POST("/api/auth/invite/accept", { body })),
    onSuccess: () => {
      client.clear();
      void navigate("/", { replace: true });
    },
  });

  if (info.isPending) return <Skeleton className="m-4 h-40" />;
  if (info.isError) {
    return (
      <Shell title="Einladung">
        <ErrorText error={info.error} />
      </Shell>
    );
  }
  const existing = info.data.username;
  return (
    <Shell title={existing ? "Neues Passwort" : "Willkommen"}>
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          accept.mutate({
            token,
            password: field(event, "password"),
            ...(existing
              ? {}
              : {
                  username: field(event, "username"),
                  display_name: field(event, "display_name"),
                }),
          });
        }}
      >
        {existing ? (
          <p className="text-ink-2">Für das Konto „{existing}“.</p>
        ) : (
          <NewAccountFields />
        )}
        <PasswordInput />
        <ErrorText error={accept.error} />
        <Button type="submit" variant="primary" className="w-full" disabled={accept.isPending}>
          {existing ? "Passwort speichern" : "Konto anlegen"}
        </Button>
      </form>
    </Shell>
  );
}
