# Vitalboard

Privates Gesundheits-Dashboard zum Selbstbetreiben, für mehrere Personen. Es zeigt Daten aus
Apple Health und Health Connect mit Diagrammen, Durchschnitten, Trends und Erklärungen.

> *Self-hosted, multi-user health dashboard for Apple Health and Health Connect data.
> Work in progress; documentation is in German.*

**Stand: erste nutzbare Version.** Anmeldung, Nutzerverwaltung, Import von Apple Health, CSV und
FHIR R4, Dashboard mit Diagrammen und Trends, Export und Betrieb mit Docker sind fertig. Die
Schnittstellen für FreeReps, Health Auto Export und HealthLog Sync sind gebaut und getestet, aber noch
nicht mit echten Geräten erprobt. Offen ist außerdem „Später“ im [Umsetzungsplan](docs/umsetzung.md).

## Installation

Voraussetzung: Docker mit Compose.

```sh
git clone https://github.com/unl0ck/vitalboard.git && cd vitalboard
cp .env.example .env        # POSTGRES_PASSWORD setzen: openssl rand -hex 32
docker compose up -d --build
```

Öffne dann die Adresse im Browser und lege das erste Konto an. Es ist Admin. Tu das gleich nach dem
Start: Bis dahin kann es jede Person anlegen, die den Server erreicht.
Weitere Personen lädst du in der Oberfläche unter „Nutzer“ ein.

`VITALBOARD_PUBLIC_URL` muss die Adresse sein, die du im Browser eingibst.

### HTTPS

Passkeys und sichere Cookies brauchen HTTPS mit einem Domainnamen. Stelle dafür einen
Reverse-Proxy davor und setze in `.env`:

```sh
VITALBOARD_PUBLIC_URL=https://health.example.com
VITALBOARD_TRUSTED_PROXIES=<IP oder Netz des Proxys>
```

#### Ohne Domain, nur im Heimnetz

HTTPS zusätzlich zu HTTP, mit einem selbst erzeugten Zertifikat. In `.env`:

```sh
COMPOSE_FILE=compose.yaml:compose.https.yaml
HTTPS_HOST=192.168.0.10          # IP-Adresse oder Name des Servers
VITALBOARD_TRUSTED_PROXIES=172.16.0.0/12
```

Nach `docker compose up -d` gibt es `https://<HTTPS_HOST>:8443`, HTTP bleibt erreichbar. Der Browser
warnt, bis er die Zertifizierungsstelle kennt:

```sh
docker compose cp https:/data/caddy/pki/authorities/local/root.crt vitalboard-ca.crt
```

Auf dem iPhone: Datei übertragen, Profil installieren und unter „Einstellungen → Allgemein → Info →
Zertifikatsvertrauenseinstellungen“ einschalten. Passkeys (brauchen einen Domainnamen) und HealthLog
Sync (vertraut eigenen Zertifikaten nicht) gehen so **nicht**.

#### Mit Domain

Der Proxy muss große Uploads durchlassen. Bei nginx:

```nginx
client_max_body_size 2g;
proxy_request_buffering off;
```

### Apps verbinden

Unter „Daten“ → „Verbundene Apps“:

| App | So verbindest du sie | Voraussetzung |
|---|---|---|
| [HealthLog Sync](https://github.com/MBombeck/healthlog-android-sync) (Android) | QR-Code scannen | HTTPS |
| [FreeReps](https://github.com/meltforce/FreeReps) (iPhone) | Serveradresse eintragen und anmelden | |
| Health Auto Export (iPhone) | Schlüssel erstellen, in der App als Header eintragen | |

Die **HealthLog-iPhone-App** wird nicht unterstützt.

### Logs und OpenTelemetry

Je Anfrage steht eine Zeile im Log: Methode, Adresse, Status, Dauer, Herkunft, App-Kennung und bei
Ablehnung der Grund. Inhalte, Passwörter, Tokens und Gesundheitswerte werden nicht geschrieben.

```sh
docker compose logs -f app                                   # live
docker compose exec app tail -f /data/logs/vitalboard.log    # bleibt über Updates erhalten
docker compose logs https                                    # gescheiterte HTTPS-Verbindungen
```

Steht bei `https` „error reading preface … connection reset by peer“, hat das Gerät die Verbindung
abgebrochen, meist weil es dem Zertifikat nicht traut.

Mit `VITALBOARD_OTEL_ENDPOINT=http://<collector>:4318` gehen Traces und Logs zusätzlich per OTLP/HTTP
an einen OpenTelemetry-Collector.

### Update

```sh
git pull && docker compose up -d --build
```

Die Datenbank wird beim Start aktualisiert. Vorher sichern.

### Sicherung und Wiederherstellung

```sh
docker compose exec -T db pg_dump -U vitalboard -Fc vitalboard > vitalboard.dump
```

Die Datei enthält alle Gesundheitsdaten unverschlüsselt. Bewahre sie entsprechend auf.

```sh
docker compose up -d
docker compose stop app worker
docker compose exec -T db pg_restore -U vitalboard -d vitalboard --clean --if-exists < vitalboard.dump
docker compose up -d
```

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

Voraussetzungen: [uv](https://docs.astral.sh/uv/), Node 24 und Docker.

```sh
scripts/test-db.sh          # flüchtiges PostgreSQL für die Tests
cd backend
uv sync
uv run pytest
uv run mypy && uv run ruff check && uv run ruff format --check

cd ../frontend
npm ci
npm run dev                 # neben `uv run vitalboard serve`
npm run lint && npm run check && npm test && npm run build
npm run e2e                 # Browser-Tests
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
