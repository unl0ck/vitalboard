# Umsetzungsplan

Von oben nach unten abarbeiten, **eine Aufgabe nach der anderen**. Regeln und Prüfbefehle stehen in
[AGENTS.md](../AGENTS.md). Jede Aufgabe nennt, was zu lesen ist, welche Dateien entstehen, welche Tests Pflicht
sind und wann sie fertig ist.

**Fertig heißt immer:** alle Prüfungen grün, Tests aus der Aufgabe vorhanden, Häkchen gesetzt, ein Commit.

| | Meilenstein | Ergebnis |
|---|---|---|
| M0 | Fundament | ✔ Konten, Sicherheit, Zusammenführung, CI |
| M1 | Speichern | Messwerte in der Datenbank |
| M2 | Messgrößen | alle Definitionen und Einheiten |
| M3 | Import | Apple-Export und CSV per API |
| M4 | Lesen | Übersicht, Zeitreihen, Einträge |
| M5 | Oberfläche I | Anmelden, Profil, Nutzerverwaltung |
| M6 | Oberfläche II | Dashboard und Diagramme → **erste nutzbare Version** |
| M7 | Betrieb | Docker, Update, Sicherung |
| M8 | Auswertungen | Trends, Einordnung, Zusammenhänge |
| M9 | iPhone-Sync | FreeReps und Health Auto Export |
| M10 | Android-Sync | HealthLog Sync |
| M11 | FHIR | Import und Export |
| M12 | Später | HealthLog-iPhone-App (Versuch) und weitere Formate |

---

## M0 · Fundament

- [x] **M0.1** Konten, Einladungen, Sitzungen, Passkeys, Admin (`accounts/`)
- [x] **M0.2** Sicherheits-Header, Schutz vor fremden Seiten (`web.py`)
- [x] **M0.3** Tageswerte ohne Doppelzählung (`samples/aggregation.py`)
- [x] **M0.4** Bauplan und Suche der Messgrößen (`metrics/base.py`, `metrics/registry.py`)
- [x] **M0.5** Prüfungen auf GitHub

## M1 · Speichern

Reihenfolge: M2.1 und M2.2 kommen vor M1, weil M1.3 die Schlaf-Definition braucht.

- [x] **M1.1 Tabellen für Messwerte**
  - Lesen: `referenz/datenmodell.md` (sources, samples, daily)
  - Dateien: `samples/models.py`, Eintrag in `models.py`, Migration `0002_messwerte.py`
  - Schritte: Modelle im Stil von `accounts/models.py`. Migration erzeugen und lesen: Teilindex mit `postgresql_where` und
    alle `ON DELETE CASCADE` müssen darin stehen.
  - Tests `tests/test_samples_models.py`: Konto löschen entfernt alle seine Zeilen; doppelter Primärschlüssel wird abgelehnt.

- [x] **M1.2 Schreiben**
  - Lesen: `referenz/datenmodell.md`, Abschnitt „Schreiben“
  - Dateien: `samples/writer.py`
  - Schritte: `SampleRow`, `WriteResult`, `source_kind`, `write_samples`. SQL aus der Referenz als Konstanten übernehmen und
    mit `text()` ausführen.
  - Tests `tests/test_writer.py`: zweimal schreiben fügt beim zweiten Mal 0 hinzu · doppelte Zeilen im selben Paket · `replace`
    ändert den Wert statt zu verdoppeln · unplausible Werte, `end` vor `start` und Zukunft werden verworfen · leere Liste ·
    Person A und B mit gleichen Werten stören sich nicht · `source_kind` mit „Apple Watch von Anna“, „Annas iPhone“, „Withings“.

- [x] **M1.3 Tageswerte berechnen**
  - Lesen: `referenz/datenmodell.md`, Abschnitt „Neu berechnen“; `samples/aggregation.py`
  - Dateien: `samples/daily.py`; Befehl `vitalboard rebuild` in `__main__.py` (alle Personen, alle Messgrößen)
  - Tests `tests/test_daily.py`: Summe mit Uhr und Handy · Wert um 23:30 Ortszeit landet am richtigen Tag · Schlaf über
    Mitternacht zählt zum Aufwachtag · Neuberechnung ändert Tage außerhalb des Bereichs nicht · verschwinden alle Rohwerte eines
    Tages, verschwindet auch der Tageswert · Tag der Zeitumstellung (29.03.2026) · `activity_rings` bleibt erhalten.

## M2 · Messgrößen

- [x] **M2.1 Einheiten**
  - Lesen: `referenz/messgroessen.md`, Abschnitt „Einheiten“ · Datei: `metrics/units.py`
  - Tests `tests/test_units.py`: jede Zeile der Tabelle mindestens einmal; Fahrenheit 98,6 → 37,0; unbekannte Einheit → `None`.

- [x] **M2.2 Definitionen**
  - Lesen: `referenz/messgroessen.md` · Dateien: eine je Tabellenzeile in `metrics/definitions/`
  - Schritte: Werte **genau** aus den Tabellen übernehmen, Erklärungen aus „Erklärungen“, Bereiche nur aus
    „Orientierungsbereiche“. Bei Quellen in `how` auch `source_name` und `source_url` setzen.
  - Tests: `tests/test_metrics.py` ergänzen: Anzahl der Messgrößen stimmt mit den Tabellen überein.

- [x] **M2.3 Katalog über die API**
  - Lesen: `referenz/api.md`, „GET /metrics“ · Datei: `metrics/router.py`, Eintrag in `API_ROUTERS`
  - Tests: ohne Anmeldung 401; `steps` hat Name, Einheit und Erklärung.

## M3 · Import

- [x] **M3.1 Trainings**
  - Lesen: `referenz/datenmodell.md`, „workouts“ · Dateien: `workouts/models.py`, `workouts/writer.py`, Migration `0003`
  - Schritte: `WorkoutRow` (dataclass) und `write_workouts(db, user_id, rows)`.
  - Tests: zweimal schreiben ergibt ein Training; der zweite Lauf ergänzt nur leere Felder.

- [x] **M3.2 Hochladen**
  - Lesen: `referenz/api.md`, „Daten“; Architektur Abschnitte 5 und 8
  - Dateien: `imports/models.py`, `imports/router.py`, Migration `0004`
  - Schritte: `request.stream()` in `<upload_dir>/<uuid>.part` schreiben (Dateizugriffe über `anyio.open_file`), dann umbenennen,
    dann den Auftrag anlegen. Bei jedem Fehler die Teildatei löschen (`try/finally`).
  - Tests: 202 und Datei vorhanden · zu groß 413, Datei weg · ohne Länge 411 · zweiter Import 409 · fremder Auftrag 404 ·
    Dateiname `../../etc/passwd` landet nirgends als Pfad.

- [x] **M3.3 Apple-Export lesen**
  - Lesen: `referenz/apple-export.md` **ganz**
  - Dateien: `imports/parsers/base.py`, `xml_stream.py` (Code übernehmen), `apple_health.py`, `sports.py`
  - Schnittstelle: `Parser = Callable[[Path, Settings, Callable[[int], None]], Iterator[Batch]]`; `Batch` enthält `samples`,
    `workouts`, `rings`. Weil `expat` Rückrufe benutzt, läuft das Lesen in einem Thread und übergibt Pakete über eine
    `queue.Queue(maxsize=4)`. Ausnahmen aus dem Thread weiterreichen.
  - Tests `tests/test_apple_health.py` mit kleinen, selbst geschriebenen Dateien: Schritte · Prozent ×100 · Meilen → km · alle
    Schlafnamen · Achtsamkeit · Blutdruck in `Correlation` nur einmal · Training alt und neu · Ringe · unbekannter Typ in
    `skipped_types` · fehlerhafte DTD · eigene Entity wird abgelehnt · ZIP mit `Export.xml` und `export_cda.xml` · beschädigtes
    ZIP · Größenlimit.

- [x] **M3.4 CSV lesen**
  - Lesen: `referenz/csv.md` · Datei: `imports/parsers/csv.py` · Tests: jede Regel der Seite.

- [x] **M3.5 Worker**
  - Lesen: Architektur Abschnitt 5
  - Dateien: `imports/worker.py`, Befehl `vitalboard worker`
  - Schritte: Format am **Inhalt** erkennen (ZIP-Kennung, `<?xml` oder `<HealthData`, `{`, sonst CSV). Alle zwei Sekunden nach
    Arbeit sehen. Beim Start Aufträge mit `running` als `failed` abschließen (neu einreihen könnte bei einer Datei, die den Worker abstürzen lässt, endlos laufen). Alles in einer
    Transaktion, Fortschritt höchstens jede Sekunde über eine zweite Verbindung. Danach `rebuild_daily` je Messgröße.
    `InvalidFileError` → Text in `error`. Jede andere Ausnahme → „Unerwarteter Fehler beim Import“, Details nur ins Log und ohne
    Werte. Datei in jedem Fall löschen. Stündlich abgelaufene Sitzungen, Einladungen, Challenges und verwaiste Dateien löschen.
  - Tests `tests/test_worker.py`: Datei → `done`, Werte in `daily` · Fehler → `failed`, **nichts** gespeichert, Datei weg · zweiter
    Import derselben Datei fügt 0 hinzu.
  - Zusatz: `scripts/make_export.py --years 3` erzeugt einen großen, erfundenen Export. Ziel: 1 Million Einträge in unter 3 Minuten
    und unter 500 MB Speicher. Gemessene Werte im Commit nennen.
  - Gemessen am 01.01.2027 auf einem stark ausgelasteten 4-Kern-Rechner: 350.000 Einträge in 86 s, Spitze 170 MB. Das Speicherziel ist erreicht, das Zeitziel hochgerechnet (ca. 260 s je Million) **noch nicht**; auf freier Maschine erneut messen.

- [x] **M3.6 Export und Löschen**
  - Lesen: `referenz/api.md`, „Daten“
  - Tests: CSV-Export lässt sich in ein leeres Konto einlesen und ergibt dieselben Tageswerte · Löschen mit falschem Passwort 403 ·
    Löschen betrifft nur die eigene Person.

## M4 · Lesen

- [x] **M4.1 Übersicht**: `samples/router.py`, `samples/series.py`
  - Lesen: `referenz/api.md`, „GET /overview“
  - Tests: leeres Konto · nur vorhandene Messgrößen · heutiger Tag fehlt im Durchschnitt bei `SUM` · fremde Daten unsichtbar.

- [x] **M4.2 Zeitreihen**
  - Lesen: `referenz/api.md`, „series“ **ganz**
  - Schritte: Zeitraum und Abschnitte in einer reinen Funktion `window(range, end) -> Window` berechnen und getrennt testen.
  - Tests: alle fünf Zeiträume · Jahr über den Jahreswechsel · Schaltjahr · Tage ohne Daten fehlen · `previous_end` und `next_end` ·
    Ende in der Zukunft 422 · Schlaf mit `segments` · Tag der Zeitumstellung mit 23 Stunden.

- [x] **M4.3 Einträge und Blutdruck**
  - Tests: anlegen, sehen, löschen · importierte Werte lassen sich nicht löschen · Messgröße ohne `manual` 422 · unplausibler Wert 422 ·
    Tageswert stimmt nach jedem Schritt.

- [x] **M4.4 Trainings lesen**: `workouts/router.py`. Tests: Blättern, fremdes Training 404.

- [x] **M4.5 Beispieldaten**: Befehl `vitalboard demo <benutzername>` füllt ein **leeres** Konto mit 400 Tagen glaubhafter, erfundener
  Daten für alle Messgrößen (fester Zufallsstartwert). Bricht ab, wenn das Konto schon Daten hat.

## M5 · Oberfläche I

- [x] **M5.1 Gerüst**
  - Lesen: `referenz/oberflaeche.md` **ganz**; Architektur Abschnitte 3 und 4
  - Schritte: Vite-Projekt in `frontend/` mit React, TypeScript, Tailwind 4 (`@tailwindcss/vite`), TanStack Query, React Router,
    `openapi-fetch`, `lucide-react`, `@simplewebauthn/browser`; zum Entwickeln Biome, Vitest, Playwright.
    `tsconfig`: `strict`, `noUncheckedIndexedAccess`, `verbatimModuleSyntax`, Pfad `@/*` → `src/*`. Vite leitet `/api` an
    `http://127.0.0.1:8000` weiter; dabei `changeOrigin: false` lassen, sonst greift der Schutz vor fremden Seiten.
  - Skripte: `dev`, `check` (`tsc --noEmit`), `lint` (`biome ci`), `test`, `build`, `api` (erzeugt `src/api/schema.d.ts` aus
    `python -m vitalboard.openapi` mit `openapi-typescript`; braucht TypeScript 5, deshalb über
    `npx -p openapi-typescript@7 -p typescript@5`).
  - `build.assetsInlineLimit: 0` setzen: Die Sicherheitsregeln erlauben keine eingebetteten Skripte oder Stile.
  - CI um einen Job `frontend` ergänzen, der auch prüft, dass `schema.d.ts` aktuell ist.

- [x] **M5.2 Farben und Bausteine**: `app/theme.css`, `ui/*`, `ui/format.ts`
  - Tests: `format.ts` (Zahlen, Dauer, Heute und Gestern), `Delta` (Farbe und Pfeil in allen vier Fällen).

- [x] **M5.3 Anmelden und Einladung**
  - Schritte: 401 leitet zu `/anmelden` und danach zurück. Zieladresse prüfen (Regel in `sync-iphone.md`, „Anmeldung“, Punkt 4).
    Passkey-Knopf nur, wenn `/auth/config` und der Browser es können.
  - Browser-Test: Einladung → angemeldet → abmelden → anmelden.

- [x] **M5.4 Rahmen, Profil, Nutzerverwaltung**
  - Browser-Tests bei 390 px und 1280 px: Passkey anlegen und damit anmelden (virtueller Authenticator über CDP) · Admin lädt ein, Link wird
    einmal angezeigt und lässt sich kopieren · normale Person sieht `/nutzer` nicht.

## M6 · Oberfläche II

- [x] **M6.1 Diagramme**: `charts/*` und `charts/scale.ts`
  - Lesen: `referenz/oberflaeche.md`, „Regeln für Diagramme“
  - Tests: `scale.ts` (runde Achsenwerte, nur gleiche Werte, ein Punkt, leer) · Pfeiltasten wechseln den Punkt · Tabelle zeigt dieselben
    Werte.

- [x] **M6.2 Registry und Karten**: `metrics/types.ts`, `metrics/registry.ts` (Code übernehmen), `metrics/MetricCard.tsx`,
  `metrics/definitions/*`
  - Test: Messgröße ohne eigene Datei bekommt eine Karte; Blutdruck erscheint einmal statt zweimal.

- [x] **M6.3 Übersicht und Entdecken**: Anheften, Reihenfolge ändern (Knöpfe „Nach oben“ und „Nach unten“), Suche. Standard bei leerem
  `pinned`: activity_rings, steps, sleep, heart_rate, body_mass, soweit Daten vorhanden.

- [x] **M6.4 Messgröße im Detail**: Zeitraum in der Adresse (`?zeitraum=week&bis=2026-01-05`), Vor und Zurück, Kennzahlen, Erklärung mit
  Quelle, Einträge, Handeintrag.

- [x] **M6.5 Trainings und Daten**: Hochladen per Knopf oder Ziehen, Fortschritt des Uploads mit `XMLHttpRequest`, danach Fortschritt des
  Imports jede Sekunde abfragen. Ergebnis verständlich zeigen, zum Beispiel „118.000 neue Werte, 3 Datenarten nicht unterstützt“. Kurze
  Anleitung für den Export am iPhone.

- [x] **M6.6 Als App installierbar**: `manifest.webmanifest`, Symbole (192, 512, maskable, 180 für Apple), `theme-color`. **Kein** Service Worker,
  der Gesundheitsdaten zwischenspeichert.
  - Browser-Tests: Demo-Konto, alle Seiten hell und dunkel bei 390 px und 1280 px, kein waagerechtes Scrollen, keine Fehler in der Konsole
    (auch keine CSP-Meldungen), axe ohne Befund. Danach Bildschirmfotos **ansehen** und Auffälliges beheben.

## M7 · Betrieb

- [x] **M7.1 Docker**
  - Dateien: `Dockerfile` (drei Stufen: `node:24-slim` baut das Frontend, `python:3.14-slim` mit uv installiert, letzte Stufe nur mit `.venv` und
    `web/`), `compose.yaml`, `.env.example`
  - Vorgaben `compose.yaml`: Dienste `app`, `worker`, `db` (`postgres:18-alpine`, Volume auf `/var/lib/postgresql`, ohne veröffentlichten Port);
    gemeinsames Volume `uploads`; Passwort der Datenbank Pflicht (`${POSTGRES_PASSWORD:?}`); `user: 1000:1000`, `read_only: true` mit `tmpfs: /tmp`,
    `cap_drop: [ALL]`, `no-new-privileges` für app und worker; `worker` startet erst, wenn `app` gesund ist (Migration fertig); `mem_limit`
    app 512m, worker 768m, db 512m.
  - Prüfen: von null starten, Admin-Link aus dem Log benutzen, Demo-Export hochladen, Container neu starten, Daten noch da.

- [x] **M7.2 Anleitung im README**: Installation, HTTPS über Reverse-Proxy (`VITALBOARD_PUBLIC_URL`, `VITALBOARD_TRUSTED_PROXIES`, Upload-Größe des
  Proxys mindestens 2 GB, bei nginx `client_max_body_size` und `proxy_request_buffering off`), Update, Sicherung mit `pg_dump` und Wiederherstellung.
  Sicherung und Wiederherstellung einmal wirklich ausführen.

- [x] **M7.3 Veröffentlichung**: GitHub-Workflow baut bei Tag `v*` ein Image für amd64 und arm64 und legt es in ghcr.io ab. Aktionen mit
  Commit-Hash festschreiben.

## M8 · Auswertungen

- [x] **M8.1 Statistik**: `insights/statistics.py`
  - Lesen: `referenz/auswertungen.md` **ganz**; Code übernehmen
  - Tests: klarer Anstieg erkannt · konstante Werte stabil · Zufallswerte (fester Startwert, 500 Läufe) höchstens 3 % Fehlalarm · Ausreißer kippt
    den Trend nicht · Versatz bei `correlation` · zu wenig Daten → `None` · Einschlafzeiten um Mitternacht.
- [x] **M8.2 Texte und API**: `insights/texts.py`, `insights/router.py`. Tests: jede Vorlage; Zahlen im deutschen Format.
- [x] **M8.3 Anzeige**: Hinweise auf der Übersicht, Bereich „Einordnung“ mit üblichem Bereich im Diagramm, Wochentage, Bestwerte, Zusammenhänge. Immer
  mit „Orientierung, keine Diagnose“.

## M9 · iPhone-Sync

- [ ] **M9.1 App-Schlüssel**
  - Lesen: `referenz/datenmodell.md`, „Tabellen für den App-Sync“; Architektur Abschnitt 8
  - Dateien: `sync/models.py`, `sync/tokens.py`, `sync/apps_router.py`, Migration `0005`
  - Schritte: `require_token(scope)` als FastAPI-Abhängigkeit. Schlüssel: `vb_` und 32 Byte Zufall, gespeichert als SHA-256.
  - Tests: falscher Scope 403 · widerrufen 401 · gesperrtes Konto 401 · Schlüssel öffnet **keinen** Endpunkt unter `/api/me`, `/api/overview`,
    `/api/admin` · Sitzungs-Cookie öffnet `/api/v1/ingest` nicht.
- [ ] **M9.2 Daten annehmen**
  - Lesen: `referenz/sync-iphone.md` **ganz**
  - Dateien: `sync/freereps/schemas.py`, `mapping.py` (rein, ohne Datenbank), `router.py`
  - Tests: jede Zeile der Zuordnungstabelle · Stundensumme zweimal mit anderem Wert ersetzt · Export-Einzelwerte plus Stundensumme zählen nicht doppelt ·
    Prozent bei beiden Clients · beide Adressen von `ingest` · Status ist genau 200.
- [ ] **M9.3 Stand und Freigaben**: `sync-state`, `allowlist`, `me`, `version`. Test: Werte aus dem Apple-Export tauchen in `sync-state` nicht auf.
- [ ] **M9.4 Anmeldung aus der App** mit PKCE
  - Tests: ganzer Ablauf · falscher `code_verifier` · Code zweimal · abgelaufener Code · ungültige `code_challenge` leitet nicht weiter · Ziel
    `//boese.example` nach der Anmeldung wird abgelehnt.
- [ ] **M9.5 Seite „Verbundene Apps“** mit Anleitung für beide Apps und letztem Abgleich. Danach **von einem Menschen** mit echtem iPhone prüfen lassen:
  FreeReps anmelden, abgleichen, Tageswerte mit Apple Health vergleichen; ein HAE-Paket ansehen und die Prozent-Regel bestätigen.

## M10 · Android-Sync

- [ ] **M10.1 Koppeln**
  - Lesen: `referenz/sync-android.md` **ganz**
  - Dateien: `sync/health_connect/errors.py`, `schemas.py`, `router.py`. QR-Code im Frontend mit `qrcode-generator` als SVG (Abhängigkeit in der
    Architektur eintragen).
  - Tests: jede Zeile der Fehlertabelle mit **genauem** Umschlag.
- [ ] **M10.2 Stand** (`state`). Test: Antwort vollständig, `wantedTypes` entspricht der Tabelle.
- [ ] **M10.3 Pakete annehmen**: `mapping.py` (rein), `service.py`
  - Tests: jeder Typ und jede Summe · ein Ergebnis je Eintrag mit richtigem `index` · ein kaputter Eintrag lässt die anderen durch · `updated`,
    `unchanged`, `deleted`, `not_found` · Pulsreihe in zwei Teilen · gzip und gzip-Bombe · Wiederholung mit gleichem Schlüssel · Tagessumme 0 bei Wasser ·
    `stale` · Tageswerte nach dem Löschen richtig.
- [ ] **M10.4 Echter Test** durch einen Menschen mit der App.

## M11 · FHIR

- [ ] **M11.1 Export** und **M11.2 Import**
  - Lesen: `referenz/fhir.md` · Dateien: `fhir/schemas.py`, `fhir/export.py`, `imports/parsers/fhir.py`
  - Tests: Rundlauf · Blutdruck als eine Observation · `entered-in-error` · mmol/L · unbekannter Code gezählt.
  - Ein Beispiel-Bundle mit dem offiziellen HL7-Validator prüfen (Java, nur einmal von Hand) und das Ergebnis im Commit nennen.

## M12 · Später

Erst nach Rückfrage beginnen.

- [ ] **M12.1 HealthLog-iPhone-App, Versuch mit Zeitgrenze.** Die App ist ein vollständiger Client mit über 250 Endpunkten. Frage: Lässt sie sich mit wenigen
  Endpunkten zum reinen Abgleich bewegen?
  - Vermutlich nötig: `GET /api/version`, `POST /api/auth/login`, `POST /api/auth/refresh`, `GET /api/auth/me`, `GET /api/sync/state`, `POST /api/devices`,
    `POST /api/measurements/batch`, `POST /api/workouts/batch`, `DELETE /api/measurements/by-external-ids`, `GET /api/meta/capabilities`.
  - Vorgehen: Diese Adressen kollidieren nicht mit unseren (`/api/me` statt `/api/auth/me`; **Achtung** bei `POST /api/auth/login`: gleicher Pfad, anderes
    Format. Unterscheiden am Header `X-Client-Type: native`). Fehlende Aufrufe nur mit Methode und Pfad protokollieren, nie mit Inhalt.
  - Grundlage ist nur beobachtetes Verhalten und die öffentliche API-Beschreibung, **kein Quellcode** (Lizenz).
  - **Abbruch**, wenn die App nach diesen Endpunkten nicht über die Anmeldung hinauskommt oder ohne Medikamente, Stimmung und Dashboard Fehler zeigt.
    Ergebnis hier notieren. FreeReps deckt das iPhone bereits ab.
- [ ] **M12.2** Health-Connect-Export als Datei (`Health Connect.zip` mit SQLite)
- [ ] **M12.3** Trainings aus FIT, GPX und TCX
- [ ] **M12.4** IEEE 1752.1 / Open mHealth als zusätzliches Austauschformat
- [ ] **M12.5** Anmeldung über OpenID Connect (Authentik, Keycloak)

---

## Offene Fragen

*(Hier eintragen, was beim Umsetzen unklar ist. Datum, Aufgabe, Frage.)*

- **Health Auto Export:** Ob Prozentwerte als 97 oder 0,97 ankommen, ist nicht an einem echten Paket geprüft (M9.5).
- **FreeReps:** Version 2.4 verlangt laut Projektseite iOS 27. Ob ältere Versionen im App Store ladbar bleiben, ist offen.
