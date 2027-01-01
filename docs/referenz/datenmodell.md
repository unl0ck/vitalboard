# Datenmodell

Vorhanden sind `users`, `sessions`, `passkeys`, `passkey_challenges` und `invites` (Migration
`0001`). Diese Seite beschreibt die neuen Tabellen. Alle Zeitpunkte sind `timestamptz`. Alle
Fremdschlüssel auf `users` haben `ON DELETE CASCADE`: Wer ein Konto löscht, löscht alle Daten.

## sources — woher ein Wert stammt

| Spalte | Typ | Hinweis |
|---|---|---|
| id | integer, Identity, PK | |
| user_id | integer, FK users | |
| name | varchar(120) | z. B. „Apple Watch von Anna“ |
| kind | varchar(12) | Wert aus `SourceKind` |

Eindeutig: `(user_id, name, kind)`

**`kind` bestimmen** (Funktion `source_kind(name, device)` in `samples/writer.py`, Vergleich ohne
Groß- und Kleinschreibung):

1. enthält `device` oder `name` „watch“ → `watch`
2. enthält `device` oder `name` „iphone“ → `phone`
3. sonst `other`

`manual`, `merged_hour` und `merged_day` setzt der Aufrufer ausdrücklich.

## samples — Rohwerte

| Spalte | Typ | Hinweis |
|---|---|---|
| user_id | integer | **ohne** Fremdschlüssel (Tempo beim Import); gelöscht wird über `source_id` |
| metric | varchar(40) | `Metric.id` |
| start_at, end_at | timestamptz | gleich bei Einzelmessungen |
| source_id | integer, FK sources, CASCADE | |
| value | double precision | in der Einheit der Messgröße, auf 4 Stellen gerundet |
| low, high | double precision, NULL | nur bei zusammengefassten Werten (Puls je Stunde) |
| external_id | varchar(80), NULL | z. B. `hc:<uuid>`, zum Ändern und Löschen durch die App |

- Primärschlüssel: `(user_id, metric, start_at, end_at, source_id, value)`
- Index: `(user_id, external_id) WHERE external_id IS NOT NULL`

Schlaf liegt ebenfalls hier: `metric = 'sleep'`, `value` ist die Phase aus `Stage`.
Blutdruck sind zwei Zeilen: `blood_pressure_systolic` und `blood_pressure_diastolic`.

## daily — Tageswerte

| Spalte | Typ | Hinweis |
|---|---|---|
| user_id | integer, FK users | |
| metric | varchar(40) | |
| day | date | Ortszeit, siehe Architektur Abschnitt 7 |
| value, low, high | double precision | aus `DayValue` |
| count | integer | Zahl der Rohwerte |
| extra | jsonb | Standard `{}`; Schlafphasen, Ringe |

Primärschlüssel: `(user_id, metric, day)`

Die Ringe (`activity_rings`) haben keine Rohwerte. Sie werden direkt in `daily` geschrieben und
beim Neuberechnen **nicht** gelöscht. `value` ist die Bewegung in kcal, `extra` enthält `move`,
`move_goal`, `exercise`, `exercise_goal`, `stand` und `stand_goal`.

## workouts und workout_details

`workouts`: id uuid (uuid7) PK · user_id · sport varchar(40) · start_at · end_at · duration_s
double · energy_kcal · distance_m · elevation_m · steps · hr_avg · hr_min · hr_max (alle NULL
erlaubt) · title varchar(400) NULL · source_id FK sources · external_id varchar(80) NULL

Eindeutig: `(user_id, sport, start_at, end_at)`. Kommt ein Training erneut, werden nur leere Felder
ergänzt (`ON CONFLICT DO UPDATE SET energy_kcal = COALESCE(workouts.energy_kcal, excluded.energy_kcal)`
und so weiter).

`workout_details`: workout_id uuid PK, FK workouts CASCADE · route jsonb NULL
(`[[zeit, lat, lon, höhe], …]`) · heart_rate jsonb NULL (`[[zeit, bpm], …]`). Getrennt, damit Listen
schnell bleiben.

**`sport`** ist eine eigene, kurze Liste: `walking running cycling hiking swimming rowing elliptical
stairs strength hiit yoga pilates dance soccer basketball tennis table_tennis badminton volleyball
handball golf skiing snowboarding skating climbing martial_arts boxing stretching mindfulness
paddling surfing sailing diving other`

## imports

id uuid PK · user_id · filename varchar(255) · size bigint · status varchar(10)
(`queued running done failed`) · progress smallint 0–100 · result jsonb (`{}`) · error varchar(500)
NULL · created_at · started_at NULL · finished_at NULL

Eindeutiger Teilindex: `(user_id) WHERE status IN ('queued','running')`. So läuft je Person nur ein
Import. Die Datei liegt unter `<upload_dir>/<id>`; der Dateiname der Person wird nie als Pfad benutzt.

`result`: `{"format": "apple_health", "read": 120000, "added": 118000, "workouts": 40,
"metrics": {"steps": 5000}, "skipped_types": {"HeadphoneAudioExposure": 30}, "invalid": 2}`

## Tabellen für den App-Sync (M9, M10)

`api_tokens`: id uuid PK · user_id · token_hash bytea(32) unique · scope varchar(20)
(`freereps`, `health_connect`) · name varchar(120) · install_id varchar(128) NULL · created_at ·
last_used_at NULL · expires_at NULL. Eindeutig: `(install_id) WHERE install_id IS NOT NULL`

`pairing_codes`: code_hash bytea(32) PK · user_id · scope · challenge varchar(43) NULL ·
device_name varchar(120) · expires_at

`idempotency_keys`: token_id uuid FK api_tokens CASCADE · key varchar(128) · body_hash bytea(32) ·
response jsonb · created_at. PK `(token_id, key, body_hash)`. Der Worker löscht Einträge nach 24 Stunden.

## Schreiben: samples/writer.py

```python
@dataclass(frozen=True, slots=True)
class SampleRow:
    metric: str
    start: datetime
    end: datetime
    value: float
    source_name: str
    source_kind: SourceKind
    low: float | None = None
    high: float | None = None
    external_id: str | None = None

@dataclass(slots=True)
class WriteResult:
    added: dict[str, int]                              # je Messgröße
    ranges: dict[str, tuple[datetime, datetime]]       # neu zu berechnender Bereich

async def write_samples(
    db: AsyncSession, user_id: int, rows: Sequence[SampleRow], *, replace: bool = False
) -> WriteResult: ...
```

`replace=False` für Einzelwerte, `replace=True` für Stunden- und Tagessummen. Ablauf:

1. Zeilen verwerfen, deren Wert außerhalb von `Metric.valid` liegt, deren `end` vor `start` liegt
   oder die mehr als einen Tag in der Zukunft beginnen. `value` auf 4 Stellen runden.
2. Quellen anlegen: `INSERT … ON CONFLICT DO NOTHING`, danach die IDs lesen.
3. Mit `COPY` in eine temporäre Tabelle schreiben.
4. Bei `replace`: veraltete Zeilen löschen.
5. Einfügen und die betroffenen Bereiche zurückgeben.

Das SQL ist geprüft und kann so übernommen werden. `:user_id` ist ein Parameter.

```sql
-- sql:staging
CREATE TEMP TABLE IF NOT EXISTS staging (
    metric text, start_at timestamptz, end_at timestamptz, source_id int,
    value float8, low float8, high float8, external_id text
) ON COMMIT DELETE ROWS;
```

```sql
-- sql:clear
TRUNCATE staging;
```

```sql
-- sql:replace
DELETE FROM samples s
USING (SELECT DISTINCT metric, start_at, source_id FROM staging) n
WHERE s.user_id = :user_id
  AND s.metric = n.metric AND s.start_at = n.start_at AND s.source_id = n.source_id
  AND NOT EXISTS (
      SELECT 1 FROM staging t
      WHERE t.metric = s.metric AND t.start_at = s.start_at AND t.end_at = s.end_at
        AND t.source_id = s.source_id AND t.value = s.value
  );
```

```sql
-- sql:insert
WITH added AS (
    INSERT INTO samples
        (user_id, metric, start_at, end_at, source_id, value, low, high, external_id)
    SELECT :user_id, metric, start_at, end_at, source_id, value, low, high, external_id
    FROM staging
    ON CONFLICT DO NOTHING
    RETURNING metric, start_at
)
SELECT metric, count(*) AS added, min(start_at) AS first, max(start_at) AS last
FROM added GROUP BY metric;
```

Für `COPY` die psycopg-Verbindung hinter SQLAlchemy benutzen:

```python
connection = await db.connection()
raw = (await connection.get_raw_connection()).driver_connection
async with raw.cursor() as cursor, cursor.copy(
    "COPY staging (metric, start_at, end_at, source_id, value, low, high, external_id) FROM STDIN"
) as copy:
    for row in rows:
        await copy.write_row(row)
```

## Neu berechnen: samples/daily.py

`async def rebuild_daily(db, user_id, metric, first: datetime, last: datetime, tz) -> None`

1. Bereich auf ganze Tage erweitern: bei `sleep` mit `night_of` und `night_bounds`, sonst von
   0 Uhr des Tages von `first` bis 0 Uhr des Tages nach `last`, jeweils Ortszeit.
2. `samples` zusammen mit `sources.kind` nach `start_at` sortiert **streamen**
   (`db.stream(…)`, `yield_per=5000`) und nach Tag gruppieren. Es liegt immer nur ein Tag im Speicher.
3. Je Tag die Funktion zur `Aggregation` aufrufen: `SUM` → `sum_day`, `AVERAGE` → `average_day`,
   `LATEST` → `latest_day`, `SLEEP` → `sleep_night`. `RINGS` wird übersprungen.
4. `daily` im Bereich löschen und neu einfügen. Liefert die Funktion `None`, entsteht keine Zeile.
