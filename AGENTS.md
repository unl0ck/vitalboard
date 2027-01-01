# Regeln für dieses Repository

Diese Datei gilt für KI-Assistenten und Menschen. Bei Widersprüchen gilt: diese Datei, dann
`docs/architektur.md`, dann `docs/umsetzung.md`.

## So arbeitest du

1. Öffne `docs/umsetzung.md` und nimm die **erste nicht abgehakte Aufgabe**. Immer nur eine.
2. Lies die dort genannten Referenzseiten **vollständig**, bevor du Code schreibst.
3. Schreibe Code und Tests. Orientiere dich am vorhandenen Code: `accounts/` ist das Muster für ein
   Modul, `metrics/definitions/steps.py` das Muster für eine Messgröße.
4. Führe **alle** Prüfungen unten aus. Erst wenn alle grün sind, hakst du die Aufgabe ab.
5. Ein Commit pro Aufgabe.

Fehlt dir eine Angabe, rate nicht. Notiere die Frage unter „Offene Fragen“ in
`docs/umsetzung.md` und frage nach.

## Prüfungen

```sh
scripts/test-db.sh                       # einmal, startet die Testdatenbank
cd backend
uv run ruff format && uv run ruff check
uv run mypy
uv run pytest -q
uv run alembic check                     # Modelle und Migrationen stimmen überein
```

`alembic check` braucht
`VITALBOARD_DATABASE_URL=postgresql+psycopg://postgres:test@127.0.0.1:55432/vitalboard_test`
und einen vorherigen Testlauf, der die Tabellen anlegt.

Im Ordner `frontend/`: `npm run check && npm run lint && npm test && npm run build`

Nach Änderungen an der API zuerst `npm run api`. Nach Änderungen an Oberfläche oder Anmeldung zusätzlich die
Browser-Tests `npm run e2e` (brauchen `scripts/test-db.sh` und `npm run build`). Passt die installierte
Playwright-Version nicht zum vorhandenen Browser, mit `PW_CHROMIUM=/pfad/zu/chrome` starten.

## Commits

- **Keine** `Co-Authored-By`-Zeilen, keine Hinweise auf KI-Werkzeuge, keine Modellnamen.
  Weder in Commits noch in Pull Requests, Code oder Kommentaren.
- Autor ist der in Git eingestellte Name. Git-Konfiguration nicht ändern.
- Betreff auf Deutsch, höchstens 72 Zeichen, zum Beispiel: `Import: Apple-Export einlesen`.

## Verbote

- **Keine echten Gesundheitsdaten, Passwörter, privaten Domains oder IP-Adressen** im Repository.
  Das Repository ist öffentlich. Testdaten sind erfunden.
- **Keinen Code aus HealthLog** (Server oder iPhone-App) ansehen oder übernehmen, die Lizenz passt
  nicht zu MIT. Alles Nötige steht in `docs/referenz/`.
- Keine neue Abhängigkeit ohne Eintrag in `docs/architektur.md`, Abschnitt „Technik“.
- Keine Prüfung abschalten: kein `# type: ignore`, `any`, `eslint-disable` oder übersprungener Test,
  um eine Prüfung grün zu bekommen.
- Keine Gesundheitswerte in Logs, Fehlermeldungen oder URLs.

## Regeln für Code

- **Jede Abfrage auf Nutzerdaten filtert nach `user_id`.** Zu jedem neuen Endpunkt gehört ein Test,
  in dem Person B die Daten von Person A nicht sehen und nicht ändern kann.
- Bezeichner im Code sind Englisch, Texte für Nutzer und Kommentare Deutsch.
- Kommentare erklären das Warum, nicht das Was.
- Zeitpunkte sind immer `datetime` mit Zeitzone und liegen in UTC in der Datenbank.
- Fachlogik gehört in Funktionen ohne Datenbank und ohne HTTP, damit sie einfach zu testen ist.
- Backend: `async` überall, `mypy --strict`. Frontend: TypeScript `strict`.
- Migrationen: `uv run alembic revision --autogenerate --rev-id 0002 -m stichwort`, danach lesen und
  prüfen. Bereits veröffentlichte Migrationen nie ändern.
