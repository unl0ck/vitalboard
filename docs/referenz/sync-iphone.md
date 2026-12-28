# iPhone-Sync: FreeReps und Health Auto Export

Beide Apps schicken dasselbe JSON-Grundformat an denselben Endpunkt.

| App | Kosten, Lizenz | Erkennung |
|---|---|---|
| [FreeReps](https://apps.apple.com/us/app/freereps/id6760661354) | MIT; Version 2.4 verlangt laut Projekt iOS 27 | Header `X-FreeReps-Client: freereps-ios` |
| [Health Auto Export](https://help.healthyapps.dev/) (HAE) | Automatisierung kostenpflichtig | Header fehlt |

Quellenstand: FreeReps-Repository vom 28.12.2026. Alle Endpunkte liegen **ohne** `/api`-Präfix-Router
in einem eigenen `APIRouter` und stehen nicht im OpenAPI-Schema (`include_in_schema=False`).

**Grenze auf iOS:** Gesundheitsdaten sind nur bei entsperrtem iPhone lesbar. FreeReps gleicht ab, wenn
man die App, das Widget oder einen Kurzbefehl benutzt. Das ist eine Vorgabe von Apple.

## Endpunkte

Anmeldung überall mit `Authorization: Bearer <token>` und Scope `freereps`, wenn nicht anders
angegeben. FreeReps wertet **nur Status 200** als Erfolg. Fehlerkörper: `{"error": "text"}`.

| Methode und Pfad | Anmeldung | Antwort |
|---|---|---|
| `GET /api/v1/version` | keine | `{"server": "vitalboard", "version": "0.1.0"}` |
| `GET /api/v1/me` | ja | `{"login": "anna", "display_name": "Anna", "is_admin": false, "auth_method": "token", "auth_enabled": true}` |
| `GET /api/v1/allowlist` | ja | `[{"metric_name": "step_count", "enabled": true}, …]` |
| `GET /api/v1/sync-state` | ja | siehe unten |
| `POST /api/v1/ingest/` **und** `/api/v1/ingest` | ja | siehe unten |
| `GET /auth/methods` | keine | `{"methods": ["password"]}` |
| `GET /app-login/authorize` | Browser-Sitzung | Bestätigungsseite, siehe Anmeldung |
| `POST /api/v1/app-login/token` | keine | `{"token": "…", "login": "anna", "display_name": "Anna"}` |
| `DELETE /api/v1/app-login/token` | ja | 204, widerruft den benutzten Schlüssel |

Beide Schreibweisen von `ingest` ausdrücklich anlegen: Eine Weiterleitung würde den Schlüssel verlieren.

### allowlist

Ein Eintrag `enabled: true` je Messgröße mit `hae`-Name. Zusätzlich `enabled: false` für alles, was
FreeReps senden kann, wir aber nicht kennen. So liest die App diese Werte gar nicht erst:

`distance_swimming apple_move_time apple_stand_time swimming_stroke_count dietary_sugar
dietary_fiber dietary_fat_saturated dietary_fat_monounsaturated dietary_fat_polyunsaturated
dietary_cholesterol dietary_sodium dietary_potassium dietary_calcium dietary_iron dietary_magnesium
dietary_zinc dietary_vitamin_c dietary_vitamin_d running_speed running_stride_length
running_ground_contact_time running_vertical_oscillation running_power physical_effort cycling_speed
cycling_power cycling_functional_threshold_power cycling_cadence estimated_workout_effort_score
workout_effort_score`

Die Liste zur Laufzeit gegen `by_hae_name()` prüfen: Was dort steht, ist immer `enabled: true`.

### sync-state

Sagt der App nach einer Neuinstallation, wo sie weitermachen kann.

```json
{
  "client": "freereps-ios",
  "server_now": "2026-01-05T12:00:00Z",
  "checkpoints": [
    {"domain": "metrics", "item": "step_count", "newest_sample": "2026-01-05T11:00:00Z", "row_count": 812},
    {"domain": "workouts", "item": "", "newest_sample": "2026-01-04T17:00:00Z", "row_count": 40}
  ]
}
```

`domain`: `metrics` (mit `item` = HAE-Name), `workouts`, `activity_summaries`, `category_samples`
(neuester Schlafwert). Nur Daten zählen, die **dieser Schlüssel** geliefert hat. Dafür bekommen alle
Zeilen aus diesem Weg `external_id = "fr:" + …`. Sonst glaubt die App, der Apple-Export sei schon ihr Stand,
und überspringt Daten. Bereiche ohne Daten weglassen.

## Nutzdaten

```json
{"data": {
  "metrics": [
    {"name": "step_count", "units": "count", "data": [
      {"date": "2026-01-05 08:00:00 +0100", "qty": 812, "source_bundle": "com.apple.health", "source_name": "Apple Health"}]},
    {"name": "heart_rate", "units": "bpm", "data": [
      {"date": "2026-01-05 08:03:11 +0100", "qty": 62, "source_uuid": "…", "source_name": "Apple Watch"},
      {"date": "2026-01-05 09:00:00 +0100", "Min": 58, "Avg": 64, "Max": 90}]},
    {"name": "blood_pressure", "units": "mmHg", "data": [
      {"date": "2026-01-05 07:00:00 +0100", "systolic": 121, "diastolic": 79}]}
  ],
  "workouts": [{
    "id": "…", "name": "Running", "start": "2026-01-05 17:00:00 +0100", "end": "…", "duration": 1830.5,
    "activeEnergyBurned": {"qty": 310, "units": "kcal"}, "distance": {"qty": 5100, "units": "m"},
    "elevationUp": {"qty": 42, "units": "m"},
    "heartRate": {"min": {"qty": 95, "units": "bpm"}, "avg": {"qty": 150, "units": "bpm"}, "max": {"qty": 172, "units": "bpm"}},
    "heartRateData": [{"date": "…", "Min": 110, "Avg": 118, "Max": 126, "units": "bpm", "source": "Apple Watch"}],
    "route": [{"latitude": 0.0, "longitude": 0.0, "altitude": 0.0, "timestamp": "…"}]
  }],
  "category_samples": [{
    "id": "…", "type": "HKCategoryTypeIdentifierSleepAnalysis", "value": 3, "value_label": "Asleep Core",
    "start_date": "2026-01-05 01:00:00 +0100", "end_date": "2026-01-05 01:40:00 +0100", "source": "Apple Watch"}],
  "activity_summaries": [{
    "date": "2026-01-05", "active_energy": 512, "active_energy_goal": 500,
    "exercise_time": 35, "exercise_time_goal": 30, "stand_hours": 12, "stand_hours_goal": 12}]
}}
```

Alle Felder außer `data` sind optional. Unbekannte Felder und Bereiche (`ecg_recordings`,
`audiograms`, `medications`, `vision_prescriptions`, `state_of_mind`) annehmen und ignorieren.
Zeitformat: `JJJJ-MM-TT HH:MM:SS +ZZZZ`, bei Tageswerten nur das Datum.

### Zuordnung

| Fall | Ergebnis |
|---|---|
| Messgröße mit Aggregation `SUM`, Client FreeReps | **Stundensumme.** `end = start + 1 h`, `kind = merged_hour`, Quelle „Apple Health“, `replace=True` |
| `water`, `caffeine` und `daylight`, Client FreeReps | Ausnahme: FreeReps sendet Einzelwerte. `start = end`, `replace=False` |
| Messgröße mit `SUM`, Client HAE | Der Abstand hängt von der Einstellung ab. In der Anleitung „Stunden“ verlangen und wie Stundensummen behandeln |
| Punkt mit `qty` | Einzelwert, `start = end = date` |
| Punkt mit `Min`/`Avg`/`Max` | `value = Avg`, `low = Min`, `high = Max`, `replace=True` |
| `heart_rate` mit `Avg` 0 oder fehlend | `qty` verwenden |
| `blood_pressure` mit `systolic`/`diastolic` | zwei Zeilen |
| Schlaf in `category_samples` | `metric = sleep`, `value` ist direkt unsere `Stage` |
| `HKCategoryTypeIdentifierMindfulSession` | `mindful_minutes`, Dauer in Minuten |
| `sleep_analysis` von HAE mit `startDate`, `endDate`, `value` | Einzelphasen; Namen: `In Bed`, `Asleep`, `Awake`, `Core`, `Deep`, `REM` |
| `sleep_analysis` von HAE mit `totalSleep` | nicht verwertbar: überspringen und melden: „In Health Auto Export bitte ‚Summarize Data‘ ausschalten“ |

- **Prozent:** FreeReps sendet Anteile (0–1), also ×100. HAE sendet Prozentwerte. Die HAE-Regel stammt
  aus der Doku und ist **mit einem echten Paket zu bestätigen** (Aufgabe M9.5).
- **Quelle:** `source_name`, sonst „Health Auto Export“. `kind` über `source_kind`.
- **`external_id`:** `fr:<source_uuid oder id>`, ohne UUID `fr:<HAE-Name>`.
- **Training:** `name` ist Apples Bezeichnung mit Leerzeichen („Table Tennis“). Leerzeichen entfernen und
  die Tabelle in `apple-export.md` benutzen; `Mind and Body` → `mindfulness` ergänzen. `duration` in Sekunden.

### Antwort

```json
{"metrics_received": 500, "metrics_inserted": 120, "metrics_added": 118, "metrics_skipped": 2,
 "metrics_rejected": 0, "workouts_received": 1, "workouts_inserted": 1, "category_samples_inserted": 30,
 "activity_summaries_inserted": 1, "message": "ok"}
```

Grenzen: Körper höchstens 32 MB (sonst 413), 120 Aufrufe je Minute und Schlüssel (sonst 429 mit
`Retry-After`). HAE darf gzip schicken; entpackte Größe ebenfalls auf 32 MB begrenzen.

## Anmeldung in FreeReps (OAuth-Ablauf mit PKCE)

1. App prüft `GET /auth/methods`: Status 200 und eine Liste `methods`.
2. App öffnet `GET /app-login/authorize?code_challenge=…&code_challenge_method=S256&state=…&device_name=…`
   im Browserfenster.
3. **Prüfen:** `state` 1–256 Zeichen, `code_challenge` genau 43 Zeichen Base64url, Methode `S256`.
   Sonst Fehlerseite, **keine** Weiterleitung in die App.
4. Nicht angemeldet: Anmeldeseite, danach zurück zu dieser Adresse. Das Ziel nach der Anmeldung muss mit
   `/` beginnen und darf nicht mit `//` oder `/\` anfangen.
5. Angemeldet: Seite „**iPhone von Anna** möchte Gesundheitsdaten an dein Konto senden“ mit „Erlauben“ und
   „Ablehnen“. Ohne diese Bestätigung könnte jede App auf dem Handy unbemerkt einen Schlüssel holen.
6. „Erlauben“ ruft `POST /api/me/apps/authorize` mit `{code_challenge, state, device_name}` auf. Der Server
   legt einen Einmalcode an (32 Byte Zufall, 5 Minuten gültig, nur als Hash gespeichert) und antwortet
   `{"redirect": "freereps://app-login?code=…&state=…"}`. Der Browser geht dorthin. „Ablehnen“ führt zu
   `freereps://app-login?error=access_denied&state=…`.
7. App tauscht ihn ein: `POST /api/v1/app-login/token` mit `{"code": "…", "code_verifier": "…"}`. Der Server
   löscht den Code sofort und vergleicht `base64url(sha256(code_verifier))` zeitkonstant mit der Challenge.
   Fehler: 400 `{"error": "unknown or expired code"}`.

Der Host hinter `freereps://` ist für die App ohne Bedeutung, sie wertet nur das Schema aus. Schlüssel
laufen nicht ab, sind unter „Verbundene Apps“ aber jederzeit widerrufbar.

Für HAE erzeugt die Person dort einen Schlüssel von Hand. Er wird **einmal** angezeigt, zusammen mit
Adresse und Header zum Kopieren.
