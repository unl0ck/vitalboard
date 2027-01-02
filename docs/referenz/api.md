# API für die Oberfläche

Präfix `/api`, JSON, Anmeldung über das Sitzungs-Cookie. Fehler: `{"detail": "Text für die Person"}`.
Die TypeScript-Typen entstehen aus dem OpenAPI-Schema, nie von Hand.

## Vorhanden (`accounts/`)

| Methode | Pfad | Zweck |
|---|---|---|
| GET | /health | Zustand für Docker |
| GET | /auth/config | `{passkeys: bool, setup: bool}` |
| POST | /auth/setup | erstes Konto ohne Einladung, immer Admin; danach 409 |
| POST | /auth/login, /auth/logout | |
| POST | /auth/passkey/options, /auth/passkey/login | Anmeldung mit Passkey |
| POST | /auth/invite, /auth/invite/accept | Einladung oder neues Passwort |
| GET, PATCH | /me | Profil, `preferences.pinned` |
| POST | /me/password | beendet alle anderen Sitzungen |
| GET, DELETE | /me/sessions, /me/sessions/{id} | |
| GET, POST, DELETE | /me/passkeys, /me/passkeys/options, /me/passkeys/{id} | |
| GET, PATCH, DELETE | /admin/users, /admin/users/{id} | |
| POST | /admin/users/{id}/reset-link | |
| GET, POST, DELETE | /admin/invites, /admin/invites/{id} | |

## Messwerte (M4)

### GET /metrics

Alle Messgrößen: `[{id, name, category, unit, decimals, aggregation, manual, higher_is_better,
explanation: {what, how, ranges: [{label, low, high}], source_name, source_url}}]`. Für alle gleich,
deshalb im Browser unbegrenzt zwischenspeichern.

### GET /overview

Alles für die Startseite in einem Aufruf.

```json
{"today": "2026-01-05",
 "metrics": [{"id": "steps",
   "latest": {"day": "2026-01-05", "value": 8123, "low": 8123, "high": 8123, "extra": {}},
   "days": [{"day": "2025-12-30", "value": 7000}],
   "average_7": 7400, "average_28": 6900}],
 "last_import_at": "2026-01-05T07:00:00Z", "last_sync_at": null}
```

Nur Messgrößen, für die es Daten gibt. `days`: vorhandene Tage der letzten 14 Kalendertage. Genau **zwei**
Abfragen: `DISTINCT ON (metric) … ORDER BY metric, day DESC` und die letzten 28 Tage. Die Durchschnitte
enthalten den heutigen, unvollständigen Tag bei `SUM` **nicht**.

### GET /metrics/{id}/series?range=…&end=…

`range`: `day week month half_year year` · `end`: Datum, Standard heute, nicht in der Zukunft.

| range | Zeitraum bis `end` | Punkte |
|---|---|---|
| day | 1 Tag | Stunden 0–23 |
| week | 7 Tage | Tage |
| month | 30 Tage | Tage |
| half_year | 182 Tage | 26 Abschnitte zu 7 Tagen |
| year | 12 Kalendermonate bis zum Monat von `end` | Monate |

```json
{"metric": "steps", "range": "week", "bucket": "day", "from": "2025-12-30", "to": "2026-01-05",
 "points": [{"at": "2025-12-30", "value": 7000, "low": 7000, "high": 7000, "days": 1, "extra": {}}],
 "summary": {"kind": "average", "value": 7400, "low": 3100, "high": 12000, "days": 7},
 "previous_value": 6900,
 "previous_end": "2025-12-29", "next_end": null, "segments": []}
```

- `at`: bei `day` Ortszeit ohne Zeitzone (`2026-01-05T08:00`), sonst der erste Tag des Abschnitts.
- Punkte ohne Daten **fehlen**. Die Oberfläche lässt dort eine Lücke und zeichnet keine Null.
- Wochen- und Monatspunkte sind der **Durchschnitt der Tage mit Daten**, auch bei Summen. `low` und `high`
  sind Minimum und Maximum, `days` die Zahl der Tage. Zahlen in `extra` werden ebenfalls gemittelt, Texte
  weggelassen.
- `summary.kind`: `total` (Tag, `SUM`), `latest` (`LATEST`), sonst `average`.
- `previous_value`: derselbe Kennwert für den gleich langen Zeitraum davor; bei `day` immer `null`.
- Tag: `SUM` → `sum_hours`; `AVERAGE` und `LATEST` → je Stunde Mittel, Minimum, Maximum.
- Schlaf, Tag: `points` bleibt leer, `segments` enthält `{start, end, stage}` der gewählten Quelle in Ortszeit,
  `summary.value` ist die Schlafdauer.
- Unbekannte Messgröße: 404.

### Einträge

| Methode | Pfad | Hinweis |
|---|---|---|
| GET | /metrics/{id}/entries?before=…&limit=50 | Rohwerte, neueste zuerst: `{start, end, value, source, manual}`; höchstens 200 |
| POST | /metrics/{id}/entries | `{at, value}`; nur wenn `manual`; Quelle „Eigener Eintrag“, `kind = manual` |
| DELETE | /metrics/{id}/entries?at=…&value=… | löscht nur eigene Handeinträge, sonst 404 |

Blutdruck: `POST /blood-pressure` mit `{at, systolic, diastolic}` schreibt beide Werte zusammen
(diastolisch muss kleiner sein als systolisch).

### Trainings

`GET /workouts?before=…&limit=30` · `GET /workouts/{id}` mit Pulsverlauf und Strecke

## Daten (M3)

| Methode | Pfad | Hinweis |
|---|---|---|
| PUT | /imports?filename=… | Rohdaten im Körper, kein Formular; 202 mit dem Auftrag |
| GET | /imports | die letzten 20 |
| GET | /imports/{id} | Fortschritt |
| GET | /export/csv, /export/fhir | eigene Daten |
| POST | /me/health-data/delete | `{password}`; löscht Messwerte, Trainings, Quellen und Importe |

`PUT /imports`: `Content-Length` fehlt oder ist größer als erlaubt → 411 bzw. 413. Beim Schreiben mitzählen
und bei Überschreitung abbrechen. Läuft schon ein Import → 409. Bricht die Verbindung ab, die Teildatei löschen.

## Auswertungen (M8) und Apps (M9, M10)

`GET /insights` und `GET /metrics/{id}/insights` (siehe `auswertungen.md`)

`GET /me/apps` · `DELETE /me/apps/{id}` · `POST /me/apps/token` (`{name, password}`, für Health Auto Export) ·
`POST /me/apps/authorize` (FreeReps) · `POST /me/apps/pairing` (`{password}`, HealthLog Sync)
