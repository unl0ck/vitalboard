import { useMutation } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { api, unwrap } from "@/api/client";
import { useMe } from "@/api/queries";
import { Button } from "@/ui/Button";
import { Card } from "@/ui/Card";
import { ErrorText } from "@/ui/Field";
import { Skeleton } from "@/ui/states";

/** Öffnet FreeReps im Browser. Ohne diese Nachfrage bekäme jede App unbemerkt Zugang. */
export function Authorize() {
  const [params] = useSearchParams();
  const me = useMe();
  const challenge = params.get("code_challenge") ?? "";
  const state = params.get("state") ?? "";
  const device = (params.get("device_name") ?? "Ein Gerät").slice(0, 120);
  const valid =
    /^[A-Za-z0-9_-]{43}$/.test(challenge) &&
    params.get("code_challenge_method") === "S256" &&
    state.length > 0 &&
    state.length <= 256;
  const allow = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/me/apps/authorize", {
          body: { code_challenge: challenge, state, device_name: device },
        }),
      ),
    onSuccess: (data) => window.location.assign(data.redirect),
  });

  if (me.isPending) return <Skeleton className="m-4 h-40" />;
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-4 p-4">
      <h1 className="text-center font-semibold text-[28px]">App verbinden</h1>
      <Card className="space-y-3">
        {!valid ? (
          <p>Diese Anfrage ist unvollständig. Starte die Anmeldung in der App noch einmal.</p>
        ) : (
          <>
            <p>
              <strong>{device}</strong> möchte Gesundheitsdaten an das Konto „
              {me.data?.display_name}“ senden.
            </p>
            <p className="text-ink-2">Die App kann nur Daten liefern, nicht deine Werte lesen.</p>
            <ErrorText error={allow.error} />
            <Button
              variant="primary"
              className="w-full"
              disabled={allow.isPending}
              onClick={() => allow.mutate()}
            >
              Erlauben
            </Button>
            <Button
              className="w-full"
              onClick={() =>
                window.location.assign(
                  `freereps://app-login?${new URLSearchParams({ error: "access_denied", state })}`,
                )
              }
            >
              Ablehnen
            </Button>
          </>
        )}
      </Card>
    </main>
  );
}
