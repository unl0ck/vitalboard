# Architektur

## 1. Überblick

```
 iPhone                Android             Browser
 FreeReps /            HealthLog Sync      Dashboard (React)
 Health Auto Export         │                  │
      │ Bearer-Token        │ Bearer-Token     │ Sitzungs-Cookie
      ▼                     ▼                  ▼
┌──────────────────────── app (FastAPI) ────────────────────────┐
│ sync/freereps    sync/health_connect    accounts  imports  …  │
│        └──────────────┬──┘                   │                │
│                samples/writer ◄──────────────┤ Datei + Auftrag│
└───────────────────────┬──────────────────────┼────────────────┘
                        ▼                      ▼
                   PostgreSQL 18 ◄──── worker (gleicher Code)
                                       liest Exporte ein
```

Drei Container: `app`, `worker` und `db`. App und Worker nutzen dasselbe Image. Der Worker ist
getrennt, weil das Einlesen eines großen Exports minutenlang rechnet und die Oberfläche sonst
stehen bliebe.

## 2. Grundsätze

1. **Module statt Schichten.** Alles zu einem Thema liegt in einem Ordner.
2. **Messgrößen sind Daten.** Eine Datei beschreibt Name, Einheit, Zusammenfassung, Erklärung und
   fremde Bezeichnungen. Import, API und Oberfläche lesen diese Beschreibung. Kein Code fragt
   `if metric == "steps"`.
3. **Ein Weg in die Datenbank.** Jede Quelle übersetzt ihr Format in `SampleRow` und ruft
   `samples/writer.py` auf. Nur dort stehen Dublettenprüfung und Neuberechnung.
4. **Rohwerte und Tageswerte getrennt.** `samples` ist die Wahrheit. `daily` lässt sich jederzeit
   daraus neu berechnen und macht Diagramme schnell.
5. **Zweimal senden schadet nie.** Jeder Import und jeder Sync-Aufruf ist wiederholbar.
6. **Fremde Protokolle bleiben am Rand.** Ihre Eigenheiten stehen nur in `sync/` und
   `imports/parsers/`.

## 3. Verzeichnisse

`✔` ist vorhanden, der Rest entsteht laut Umsetzungsplan.

```
backend/src/vitalboard/
  app.py                 ✔ baut die FastAPI-App, bindet Router ein
  __main__.py            ✔ Kommandozeile: serve, migrate, invite (später: worker, demo)
  config.py  db.py  web.py  models.py  openapi.py   ✔
  migrations/versions/   ✔
  accounts/              ✔ Konten, Sitzungen, Passkeys, Einladungen, Admin
  metrics/
    base.py registry.py  ✔ Bauplan und automatische Suche
    definitions/         ✔ eine Datei je Messgröße
    units.py               Einheiten umrechnen
    router.py              GET /api/metrics
  samples/
    aggregation.py       ✔ Tageswerte berechnen (ohne Datenbank)
    models.py              Tabellen sources, samples, daily
    writer.py              einziger Schreibweg
    daily.py               daily aus samples neu berechnen
    series.py  router.py   Zeitreihen, Übersicht, Einträge
  workouts/                Trainings
  imports/
    models.py router.py worker.py
    parsers/base.py apple_health.py csv.py fhir.py
  sync/
    tokens.py              Zugangsschlüssel der Apps
    freereps.py            iPhone
    health_connect/        Android
  insights/
    statistics.py          Trend, Vergleich, Zusammenhang (ohne Datenbank)
    router.py
  fhir/                    Umwandlung von und nach FHIR

frontend/src/
  api/                     erzeugte Typen, Client, Abfragen
  ui/                      Bausteine ohne Fachwissen: Button, Card, Dialog …
  charts/                  Diagramme ohne Fachwissen
  metrics/                 Registry und eine Datei je Messgröße mit eigener Darstellung
  features/                Seiten: auth, overview, browse, metric, workouts, data, account, admin
  app/                     Router, Rahmen, Farbschema
```

**Erlaubte Abhängigkeiten:** `sync` und `imports` → `samples`, `workouts` → `metrics`. `insights` →
`samples` (nur lesend). `metrics` und `samples/aggregation.py` hängen von nichts ab. Im Frontend:
`features` → `metrics` → `charts` → `ui`. Nie umgekehrt.

## 4. Technik

| Bereich | Wahl | Warum |
|---|---|---|
| Python | 3.14, uv, `pyproject.toml` | Vorgabe |
| Web | FastAPI, Uvicorn | Vorgabe |
| Datenbank | PostgreSQL 18, psycopg 3 | Millionen Messwerte, paralleles Schreiben und Lesen, `COPY` |
| ORM | SQLAlchemy 2 (async), Alembic | Standard, typisiert |
| Passwörter | pwdlib mit Argon2id | aktuelle OWASP-Empfehlung |
| Passkeys | `webauthn`, `@simplewebauthn/browser` | WebAuthn-Standard |
| Frontend | React 19, TypeScript, Vite | Vorgabe TypeScript; größtes Umfeld |
| Styling | Tailwind CSS 4 mit eigenen Farbvariablen | |
| Daten im Browser | TanStack Query, `openapi-fetch` | Typen kommen aus der API |
| Router | React Router | |
| QR-Code | `qrcode-generator` | Koppeln von HealthLog Sync, ohne fremden Dienst |
| Logging | `logging`, OpenTelemetry SDK mit OTLP/HTTP | eigene Spans ohne Abfrageparameter und Inhalte |
| Symbole | `lucide-react` | freie Lizenz; Apples SF Symbols sind im Web nicht erlaubt |
| Diagramme | eigene SVG-Komponenten | volle Kontrolle, klein, barrierefrei |
| Prüfen | ruff, mypy, pytest · Biome, Vitest, Playwright | |

Bewusst **nicht** dabei: Redis und Celery (ein Auftrag in PostgreSQL genügt), eine
Diagrammbibliothek, ein UI-Baukasten, Microservices.

## 5. Datenfluss

### Datei-Import

1. Der Browser schickt die Datei als Rohdaten an `PUT /api/imports?filename=…`. Sie wird direkt auf
   die Platte geschrieben, nie ganz in den Speicher geladen.
2. Die App legt eine Zeile in `imports` mit Status `queued` an.
3. Der Worker holt sich den Auftrag mit `FOR UPDATE SKIP LOCKED`.
4. Der passende Parser liefert `SampleRow`, `WorkoutRow` und `RingsRow` in Paketen.
5. `samples/writer.py` schreibt sie und merkt sich, welche Tage neu berechnet werden müssen.
6. Der Worker berechnet `daily` neu, setzt den Status und **löscht die Datei**.

Der ganze Import ist eine Transaktion: Entweder ist alles da oder nichts. Der Fortschritt wird über
eine zweite Verbindung geschrieben.

### Live-Sync

Die App schickt kleine Pakete mit höchstens 500 Einträgen. Sie laufen im selben Aufruf durch
denselben Writer.

## 6. Doppelte Daten

Das ist der schwierigste Teil und in `samples/aggregation.py` fertig umgesetzt und getestet.
Dieselbe Bewegung kommt mehrfach an: von Uhr und Handy, als Einzelwert aus dem Export und als
Stundensumme aus der Sync-App.

| Fall | Lösung | Wo |
|---|---|---|
| Derselbe Einzelwert kommt zweimal | Primärschlüssel, zweites Einfügen wird ignoriert | `writer.py` |
| Stundensumme wird korrigiert | alte Zeile mit gleichem Beginn ersetzen (`replace`) | `writer.py` |
| Uhr und Handy zählen dieselben Schritte | je Zeitabschnitt gewinnt eine Quelle | `merge_day` |
| Export-Einzelwerte **und** Stundensummen | Stundensumme gewinnt | `merge_day` |
| Tagessumme von Health Connect | ersetzt Einzelwerte, weicht Stundensummen | `merge_day` |
| Zwei Schlaftracker | genau eine Quelle je Nacht | `best_sleep_source` |

Rangfolge der Quellen: Stundensumme → Uhr → Handy → Sonstige. Handeinträge zählen immer zusätzlich.

## 7. Zeit

- In der Datenbank liegt UTC.
- Ein **Tag** ist ein Kalendertag in der Zeitzone aus `VITALBOARD_TIMEZONE`, Standard
  `Europe/Berlin`. Sie gilt für die ganze Installation.
- Ein Wert gehört zu dem Tag, an dem er **beginnt**. Eine Nacht gehört zum Tag des Aufwachens und
  reicht von 18 bis 18 Uhr.
- Wird die Zeitzone geändert, muss `daily` neu berechnet werden (`vitalboard rebuild`).

## 8. Sicherheit

**Bereits umgesetzt** (`accounts/`, `web.py`):

- Kein offenes Registrieren. Nur solange es **kein** Konto gibt, legt die Startseite das erste an; es ist
  immer Admin. Alle weiteren entstehen über Einmal-Links, die nach 72 Stunden ablaufen. Das Token steht
  hinter `#` und gelangt so in kein Proxy-Log.
- Passwörter ab 8 Zeichen (`VITALBOARD_MIN_PASSWORD_LENGTH`, 4 bis 128), Argon2id. Passkeys mit Pflicht zur Nutzerprüfung (Face ID, PIN).
- Sitzungen liegen auf dem Server und sind einzeln widerrufbar. Gespeichert wird nur der Hash.
  Cookie: `__Host-`, `HttpOnly`, `Secure`, `SameSite=Strict`.
- Schreibende Aufrufe von fremden Seiten werden an `Sec-Fetch-Site` und `Origin` erkannt.
- Fehlversuche werden gebremst. Unbekannte Namen brauchen dieselbe Zeit wie falsche Passwörter.
- Heikle Aktionen verlangen erneut das Passwort: Passkey hinzufügen, Passwort ändern, Daten löschen.
- Strenge Content-Security-Policy ohne `unsafe-inline`.

**Für neue Teile gilt:**

- **App-Schlüssel** sind getrennt von Sitzungen, haben genau einen Zweck (`scope`) und dürfen keine
  Gesundheitsdaten lesen, nur schreiben und ihren Sync-Stand abfragen.
- **Dateien sind feindlich.** ZIP nie auf die Platte entpacken, entpackte Größe mitzählen und
  begrenzen. XML ohne DTD und ohne Entities lesen. FHIR und CSV mit Pydantic prüfen.
- **Admins** sehen Konten, aber keine Messwerte und keine Import-Inhalte.
- **Logs** enthalten keine Werte, Dateinamen oder Tokens.

**Bekannte Grenze:** Die Datenbank ist nicht verschlüsselt. Wer Zugriff auf den Server hat, kann die
Daten lesen. Schutz bieten eine verschlüsselte Platte und verschlüsselte Backups.

**Betrieb:** Passkeys, sichere Cookies und die Android-App brauchen eine **HTTPS-Adresse mit Domain**,
also einen Reverse-Proxy vor der App. Über `http://<IP>` läuft nur die Anmeldung mit Passwort.

## 9. Standards und Kompatibilität

| Standard / Format | Richtung | Meilenstein |
|---|---|---|
| Apple Health `export.zip` | Import | M3 |
| CSV (eigenes, einfaches Format) | Import, Export | M3 |
| FreeReps und Health Auto Export (iPhone) | Live-Sync | M9 |
| HealthLog Sync / Health Connect (Android) | Live-Sync | M10 |
| HL7 FHIR R4 mit LOINC und UCUM | Import, Export | M11 |
| HealthLog-iPhone-App | Live-Sync, **Versuch** | M12 |
| WebAuthn, OpenAPI 3.1, OAuth-PKCE-Ablauf | Technik | vorhanden / M9 |

**Zur HealthLog-iPhone-App:** Sie ist ein kompletter Client mit über 250 Endpunkten für Medikamente,
Labor, KI und mehr. Eine volle Nachbildung ist nicht sinnvoll. Für das iPhone ist deshalb
**FreeReps** der Hauptweg: gleiche Aufgabe, offenes Protokoll, MIT-Lizenz. M12 prüft mit
begrenztem Aufwand, ob die HealthLog-App allein für den Abgleich nutzbar ist.
