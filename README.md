# Vitalboard

Privates Gesundheits-Dashboard zum Selbstbetreiben, für mehrere Personen. Es zeigt Daten aus
Apple Health und Health Connect mit Diagrammen, Durchschnitten, Trends und Erklärungen.

> *Self-hosted, multi-user health dashboard for Apple Health and Health Connect data.
> Work in progress; documentation is in German.*

**Stand: im Aufbau.** Fertig sind Konten und Anmeldung, das Zusammenführen mehrerer Datenquellen
und der Rahmen für Messgrößen. Import, Oberfläche und Synchronisation sind geplant, siehe
[Umsetzungsplan](docs/umsetzung.md).

## Ziele

- **Mehrere Personen**, jede sieht nur ihre eigenen Daten. Auch Admins sehen keine fremden Werte.
- **Import** von Apple Health (`export.zip`), HL7 FHIR R4 und CSV.
- **Automatischer Abgleich** mit vorhandenen Apps: FreeReps und Health Auto Export auf dem iPhone,
  HealthLog Sync auf Android.
- **Modular:** Eine neue Messgröße ist eine Datei im Backend und auf Wunsch eine im Frontend.
- **Sicher:** Passkeys, Argon2id, widerrufbare Sitzungen, strenge Content-Security-Policy.

## Technik

Python 3.14, FastAPI, SQLAlchemy 2, PostgreSQL 18 · TypeScript, React 19, Vite, Tailwind CSS 4

## Entwickeln

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und Docker.

```sh
scripts/test-db.sh          # flüchtiges PostgreSQL für die Tests
cd backend
uv sync
uv run pytest
uv run mypy && uv run ruff check && uv run ruff format --check
```

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Architektur](docs/architektur.md) | Aufbau, Entscheidungen, Sicherheit |
| [Umsetzungsplan](docs/umsetzung.md) | Aufgaben in Reihenfolge, mit Abnahmekriterien |
| [Referenz](docs/referenz/) | Datenmodell, Messgrößen, Protokolle, API, Oberfläche |
| [AGENTS.md](AGENTS.md) | Regeln für KI-Assistenten und Mitwirkende |

## Hinweise

Vitalboard ist kein Medizinprodukt. Es stellt Daten dar und ersetzt keinen ärztlichen Rat.

Das Projekt ist unabhängig und steht in keiner Verbindung zu Apple, Google, FreeReps, HealthLog
oder Health Auto Export. Lizenz: [MIT](LICENSE), Hinweise zu Dritten: [NOTICE](NOTICE.md).
