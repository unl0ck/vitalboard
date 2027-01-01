import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy } from "lucide-react";
import { useState } from "react";
import { api, type Schemas, unwrap } from "@/api/client";
import { useMe } from "@/api/queries";
import { Button } from "@/ui/Button";
import { Card, PageTitle, Section } from "@/ui/Card";
import { Dialog } from "@/ui/Dialog";
import { ErrorText, Field } from "@/ui/Field";
import * as format from "@/ui/format";
import { EmptyState, ErrorState, Skeleton } from "@/ui/states";

type User = Schemas["UserOut"];
type Link = Schemas["InviteLink"];

function LinkDialog({ link, onClose }: { link: Link; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <Dialog title="Einmal-Link" onClose={onClose}>
      <div className="space-y-3">
        <p>
          Gib diesen Link weiter. Er wird nur jetzt angezeigt und gilt bis{" "}
          {format.dateTime(link.expires_at)}.
        </p>
        <input
          readOnly
          aria-label="Einmal-Link"
          value={link.url}
          onFocus={(event) => event.target.select()}
          className="min-h-11 w-full rounded-xl border border-line bg-page px-3"
        />
        {/* Die Zwischenablage gibt es nur über HTTPS und auf localhost. */}
        {navigator.clipboard && (
          <Button
            variant="primary"
            onClick={() => void navigator.clipboard.writeText(link.url).then(() => setCopied(true))}
          >
            <Copy size={18} aria-hidden /> {copied ? "Kopiert" : "Kopieren"}
          </Button>
        )}
      </div>
    </Dialog>
  );
}

export function Users() {
  const me = useMe();
  const client = useQueryClient();
  const [link, setLink] = useState<Link | null>(null);
  const [doomed, setDoomed] = useState<User | null>(null);
  const admin = !!me.data?.is_admin;
  const users = useQuery({
    queryKey: ["users"],
    queryFn: () => unwrap(api.GET("/api/admin/users")),
    enabled: admin,
  });
  const invites = useQuery({
    queryKey: ["invites"],
    queryFn: () => unwrap(api.GET("/api/admin/invites")),
    enabled: admin,
  });
  const refresh = () =>
    Promise.all(["users", "invites"].map((k) => client.invalidateQueries({ queryKey: [k] })));
  const path = (user_id: number) => ({ params: { path: { user_id } } });

  const invite = useMutation({
    mutationFn: (body: { note: string; is_admin: boolean }) =>
      unwrap(api.POST("/api/admin/invites", { body })),
    onSuccess: (data) => {
      setLink(data);
      return refresh();
    },
  });
  const change = useMutation({
    mutationFn: ({ id, ...body }: { id: number; is_admin?: boolean; is_active?: boolean }) =>
      unwrap(api.PATCH("/api/admin/users/{user_id}", { ...path(id), body })),
    onSuccess: refresh,
  });
  const reset = useMutation({
    mutationFn: (id: number) => unwrap(api.POST("/api/admin/users/{user_id}/reset-link", path(id))),
    onSuccess: setLink,
  });
  const remove = useMutation({
    mutationFn: (id: number) => unwrap(api.DELETE("/api/admin/users/{user_id}", path(id))),
    onSuccess: () => {
      setDoomed(null);
      return refresh();
    },
  });
  const withdraw = useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/admin/invites/{invite_id}", { params: { path: { invite_id: id } } })),
    onSuccess: refresh,
  });

  if (me.data && !admin) return <EmptyState title="Nur für Admins" />;
  if (users.isError) {
    return <ErrorState error={users.error} retry={() => void users.refetch()} />;
  }
  if (!users.data) return <Skeleton className="h-64" />;

  return (
    <>
      <PageTitle>Nutzer</PageTitle>
      <Section title="Einladen">
        <Card>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              invite.mutate({
                note: String(form.get("note") ?? ""),
                is_admin: form.get("admin") === "on",
              });
              event.currentTarget.reset();
            }}
          >
            <Field label="Für wen? (nur als Notiz)" name="note" maxLength={80} />
            <label className="flex min-h-11 items-center gap-2">
              <input type="checkbox" name="admin" className="size-5" /> Darf Nutzer verwalten
            </label>
            <ErrorText error={invite.error} />
            <Button type="submit" variant="primary" disabled={invite.isPending}>
              Einladungslink erstellen
            </Button>
          </form>
          <ul className="divide-y divide-line">
            {invites.data?.map((item) => (
              <li key={item.id} className="flex min-h-14 items-center gap-3">
                <span className="flex-1">
                  {item.note || "Offene Einladung"}
                  <span className="block text-[13px] text-ink-2">
                    gilt bis {format.dateTime(item.expires_at)}
                  </span>
                </span>
                <Button onClick={() => withdraw.mutate(item.id)}>Zurückziehen</Button>
              </li>
            ))}
          </ul>
        </Card>
      </Section>
      <Section title="Konten">
        <ErrorText error={change.error ?? reset.error ?? withdraw.error} />
        {users.data.map((user) => (
          <Card key={user.id} className="space-y-3">
            <div>
              <p className="font-semibold">
                {user.display_name} {user.is_me && <span className="text-ink-2">(du)</span>}
              </p>
              <p className="text-[13px] text-ink-2">
                {[
                  user.username,
                  user.is_admin ? "Admin" : null,
                  user.is_active ? null : "gesperrt",
                  user.last_seen_at ? `zuletzt ${format.dateTime(user.last_seen_at)}` : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
            {!user.is_me && (
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => reset.mutate(user.id)}>Neues Passwort</Button>
                <Button onClick={() => change.mutate({ id: user.id, is_admin: !user.is_admin })}>
                  {user.is_admin ? "Admin entziehen" : "Zum Admin machen"}
                </Button>
                <Button onClick={() => change.mutate({ id: user.id, is_active: !user.is_active })}>
                  {user.is_active ? "Sperren" : "Entsperren"}
                </Button>
                <Button variant="danger" onClick={() => setDoomed(user)}>
                  Löschen
                </Button>
              </div>
            )}
          </Card>
        ))}
      </Section>
      {link && <LinkDialog link={link} onClose={() => setLink(null)} />}
      {doomed && (
        <Dialog title="Konto löschen?" onClose={() => setDoomed(null)}>
          <div className="space-y-3">
            <p>
              Das Konto „{doomed.display_name}“ und alle seine Gesundheitsdaten werden endgültig
              gelöscht.
            </p>
            <ErrorText error={remove.error} />
            <Button variant="danger" onClick={() => remove.mutate(doomed.id)}>
              Endgültig löschen
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
