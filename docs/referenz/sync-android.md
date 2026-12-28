# Android-Sync: HealthLog Sync

[HealthLog Sync](https://github.com/MBombeck/healthlog-android-sync) (Apache-2.0) liest Health Connect
und schickt Änderungen an den Server. Quellenstand: App vom 25.12.2026, Server-Vertrag ab 1.51.

**Voraussetzung:** Die App akzeptiert in veröffentlichten Versionen nur `https://`-Adressen und folgt
keinen Weiterleitungen. Der Reverse-Proxy muss direkt antworten.

## Umschlag

Alle Antworten dieser vier Endpunkte, auch Fehler, haben diese Form. Eigene Fehlerklasse
`HealthConnectError(status, code, message)` mit eigenem Handler, **nicht** das normale `{"detail": …}`.

```json
{"data": {}, "error": null}
{"data": null, "error": "Text", "meta": {"errorCode": "health-connect.pair.code_invalid"}}
```

**Wichtig:** 401 löst nur mit diesem Umschlag „Neu verbinden“ aus. Bei 429 und 5xx wiederholt die App
später; `Retry-After` in Sekunden mitschicken. Andere Fehler wiederholt sie **nicht**.

## Endpunkte

| Methode und Pfad | Anmeldung |
|---|---|
| `GET /api/version` | keine |
| `POST /api/me/apps/pairing` (eigener, für die Oberfläche) | Sitzung und Passwort |
| `POST /api/health-connect/pair` | Code im Körper |
| `GET /api/health-connect/state` | Bearer, Scope `health_connect` |
| `POST /api/health-connect/batch` | Bearer, Scope `health_connect` |

### GET /api/version

`{"data": {"version": "0.1.0", "features": ["health-connect.sync"]}, "error": null}`

Ohne diesen Eintrag in `features` verweigert die App das Koppeln.

### Koppeln

1. Die Oberfläche holt einen Code: `hcp_` und 32 Hex-Zeichen, 10 Minuten gültig, einmal verwendbar.
2. Sie zeigt einen QR-Code mit `healthlog-sync://pair?server=<public_url>&code=<code>` und den Code als Text.
   `server` URL-kodieren.
3. Die App ruft `POST /api/health-connect/pair` auf:

```json
{"code": "hcp_0123456789abcdef0123456789abcdef", "installId": "zufall-16-bis-128-zeichen",
 "deviceModel": "Google Pixel 9", "appVersion": "1.0"}
```

Antwort: `{"data": {"token": "…", "tokenExpiresAt": "2027-01-05T12:00:00Z", "deviceId": "<uuid>",
"server": {"version": "0.1.0"}}, "error": null}`

| Fall | Status | errorCode |
|---|---|---|
| Code unbekannt, abgelaufen oder benutzt | 401 | `health-connect.pair.code_invalid` |
| `installId` gehört zu einem anderen Konto (Code bleibt gültig) | 409 | `health-connect.pair.install_taken` |
| Körper fehlerhaft | 422 | `health-connect.pair.invalid` |
| mehr als 20 Fehlversuche je IP in 15 Minuten | 429 | `http.too_many_requests` |

Koppelt dieselbe `installId` erneut mit demselben Konto, wird der alte Schlüssel ersetzt. Schlüssel gelten
365 Tage. Bleiben bei einem angenommenen Paket weniger als 30 Tage, um ein Jahr verlängern; der
Schlüssel selbst ändert sich nicht.

### GET /api/health-connect/state

```json
{"data": {
  "serverNow": "2026-01-05T12:00:00Z", "tokenExpiresAt": "2027-01-05T12:00:00Z",
  "wantedTypes": ["WeightRecord", "…"], "wantedAggregates": ["STEPS_COUNT_TOTAL", "…"],
  "skipPackages": [], "rawHeartRateDays": 90, "rawHeartRateFrom": "2025-10-07T00:00:00Z",
  "rawDenseFrom": "2025-10-07T00:00:00Z", "historyFrom": null,
  "capabilities": ["record-origin", "record-detail", "gzip", "workout-detail"],
  "storesRoutes": true, "types": {"WeightRecord": {"newestAt": null}},
  "limits": {"maxItems": 500, "maxSamples": 5000, "maxBytes": 4194304,
             "batchesPerMinute": 60, "backfillWindowDays": 7, "maxInFlight": 1}
}, "error": null}
```

- `wantedTypes`: alle Typen aus der Tabelle unten. Alles andere liest die App dann gar nicht.
- `wantedAggregates`: alle Summen aus der zweiten Tabelle, dazu `HEART_RATE_BPM` und `OXYGEN_SATURATION_PCT`.
- `rawHeartRateFrom`, `rawDenseFrom`: heute minus 90 Tage. Älteres kommt als Stundenwert.
- Zyklusdaten und Bildschirmzeit nehmen wir nicht an. Sie sind besonders sensibel und wurden nicht verlangt.

### POST /api/health-connect/batch

Header `Idempotency-Key` ist Pflicht (`^[A-Za-z0-9_\-:.]{8,128}$`), sonst 400 mit
`health-connect.batch.idempotency_key_required`. Körper optional gzip (`Content-Encoding: gzip`), höchstens
4 MiB **entpackt**; beim Entpacken mitzählen und bei Überschreitung abbrechen (413).

```json
{"phase": "live",
 "records": [
  {"id": "6b1f0c3e-0000-4000-8000-000000000001", "type": "WeightRecord", "package": "com.example.scale",
   "deviceType": 3, "device": {"manufacturer": "Example", "model": "S1"},
   "lastModified": "2026-01-05T06:12:05Z", "recordingMethod": 2,
   "time": "2026-01-05T06:12:00Z", "zoneOffsetSeconds": 3600, "fields": {"weight": 81250}},
  {"id": "…", "type": "HeartRateRecord", "start": "…Z", "end": "…Z", "samples": [{"time": "…Z", "bpm": 62}]},
  {"id": "…", "type": "SleepSessionRecord", "start": "…Z", "end": "…Z", "stages": [{"start": "…Z", "end": "…Z", "stage": 5}]},
  {"id": "…", "type": "ExerciseSessionRecord", "start": "…Z", "end": "…Z", "exerciseType": 56, "title": "Abendlauf",
   "totals": {"energyKcal": 310, "distanceM": 5100, "steps": 5600, "elevationM": 42, "heartRateMin": 95, "heartRateAvg": 150, "heartRateMax": 172, "pauseSec": 60},
   "samples": [{"time": "…Z", "bpm": 150}], "route": [{"time": "…Z", "lat": 0.0, "lon": 0.0, "alt": 0.0}]}],
 "aggregates": [
  {"metric": "STEPS_COUNT_TOTAL", "day": "2026-01-04", "value": 9123, "computedAt": "2026-01-05T06:00:00Z"},
  {"metric": "HEART_RATE_BPM", "hour": "2025-03-01T07", "zoneOffsetSeconds": 3600, "avg": 64, "min": 51, "max": 92}],
 "deletes": ["6b1f0c3e-0000-4000-8000-000000000002"]}
```

**Antwort:** genau **ein Ergebnis je Eintrag**. `index` zählt je Art (`record`, `aggregate`, `delete`) ab 0.
Fehlt eines, sendet die App das Paket immer wieder.

```json
{"data": {"accepted": 3, "results": [
  {"kind": "record", "index": 0, "status": "inserted"},
  {"kind": "record", "index": 1, "status": "skipped", "reason": "type_not_wanted"},
  {"kind": "delete", "index": 0, "status": "not_found"}]}, "error": null}
```

Erlaubte `status`: `inserted updated unchanged skipped rejected deleted not_found`. Kein anderer Wert.
`accepted` zählt alles außer `rejected`.

| Fall | Antwort |
|---|---|
| Einzelner Eintrag fehlerhaft | Status 200, dieser Eintrag `rejected` mit `reason: malformed` |
| Wert unplausibel | `rejected`, `out_of_range` |
| Typ nicht gewünscht | `skipped`, `type_not_wanted` |
| Umschlag fehlerhaft | 422 `health-connect.batch.invalid` |
| über 500 Einträge oder 5000 Pulswerte | 422 `health-connect.batch.too_large` |
| Schlüssel ungültig oder widerrufen | 401 `health-connect.device_unpaired` |
| Schlüssel mit falschem Scope, Sitzung | 403 `health-connect.device_token_required` |
| Datenbankfehler | 500 für das ganze Paket, nichts gespeichert |

Deshalb `records` und `aggregates` zunächst als `list[dict]` annehmen und jeden Eintrag einzeln mit Pydantic
prüfen. Unbekannte Felder ignorieren.

**Idempotenz:** Gleicher Schlüssel und gleicher Körper → gespeicherte Antwort mit Header
`X-Idempotent-Replay: true`. Gleicher Schlüssel, anderer Körper → normal verarbeiten.

**Speichern:** `external_id = "hc:" + id` in Kleinbuchstaben. Je Datensatz:

1. Vorhandene Zeilen mit dieser `external_id` lesen (`samples` und `workouts`).
2. Gleich → `unchanged`. Anders → alte löschen, neue schreiben → `updated`. Keine → `inserted`.
3. Ausnahme `HeartRateRecord`: Lange Reihen kommen als **mehrere Datensätze mit gleicher `id`**. Nur
   hinzufügen, nie alte Werte löschen.
4. Nach dem Paket `rebuild_daily` für alle betroffenen Bereiche aufrufen, auch für gelöschte Zeilen.

Quelle: `source_name` ist `manufacturer model`, sonst `package`, sonst „Health Connect“. `deviceType` 1 → `watch`,
2 → `phone`, sonst `other`.

## Datensätze

| type | Feld | Messgröße | Umrechnung |
|---|---|---|---|
| WeightRecord | `weight` | body_mass | g → kg |
| BodyFatRecord | `percentage` | body_fat | – (0–100) |
| LeanBodyMassRecord | `mass` | lean_body_mass | g → kg |
| HeightRecord | `height` (oberste Ebene) | height | m → cm |
| BloodPressureRecord | `systolic`, `diastolic` | zwei Messgrößen | – |
| RestingHeartRateRecord | `beats_per_minute` | resting_heart_rate | – |
| HeartRateVariabilityRmssdRecord | `heart_rate_variability_millis` | heart_rate_variability_rmssd | – |
| OxygenSaturationRecord | `percentage` | oxygen_saturation | – (0–100) |
| RespiratoryRateRecord | `rate` | respiratory_rate | – |
| BloodGlucoseRecord | `level` | blood_glucose | mmol/L → mg/dl |
| BodyTemperatureRecord | `temperature` | body_temperature | – |
| Vo2MaxRecord | `vo2_milliliters_per_minute_kilogram` | vo2_max | – |
| HeartRateRecord | `samples[].bpm` | heart_rate | je Messung eine Zeile |
| SleepSessionRecord | `stages[]` | sleep | siehe unten |
| MindfulnessSessionRecord | Dauer | mindful_minutes | Minuten |
| ExerciseSessionRecord | – | Training | siehe unten |
| NutritionRecord | `energy` (**kleine** Kalorien), `protein`, `total_carbohydrate`, `total_fat`, `caffeine` (alle g) | dietary_energy, dietary_protein, dietary_carbohydrates, dietary_fat, caffeine | energy ÷ 1000, caffeine × 1000 |

**Schlafphasen** (Health Connect → `Stage`): 1 wach → 2 · 2 schlafend → 1 · 4 leicht → 3 · 5 tief → 4 · 6 REM → 5 ·
7 wach im Bett → 2 · 0 unbekannt und 3 nicht im Bett → weglassen. Ohne Phasen: eine Zeile `ASLEEP` über die ganze
Sitzung.

## Summen

Tagessummen: `start` ist 0 Uhr, `end` 0 Uhr des Folgetags, jeweils Ortszeit; `kind = merged_day`,
Quelle „Health Connect“, `external_id = "hcd:<metric>:<day>"`, `replace=True`.

| metric | Messgröße | Umrechnung |
|---|---|---|
| STEPS_COUNT_TOTAL | steps | – |
| ACTIVE_CALORIES_TOTAL | active_energy | **kleine** Kalorien ÷ 1000 |
| BASAL_CALORIES_TOTAL | basal_energy | ÷ 1000 |
| DISTANCE_TOTAL | distance_walking_running | m → km |
| FLOORS_CLIMBED_TOTAL | flights_climbed | – |
| HYDRATION_VOLUME_TOTAL | water | Liter → ml; **0 löscht** den Tag |

`computedAt` älter als der gespeicherte Stand → `skipped`, `stale`. Dafür den Zeitpunkt in `external_id`
anhängen: `hcd:<metric>:<day>:<computedAt>`.

Stundenwerte `HEART_RATE_BPM` und `OXYGEN_SATURATION_PCT`: `hour` ist die Ortszeit zum mitgeschickten Versatz.
`value = avg`, `low = min`, `high = max`, `replace=True`. Gibt es für diese Stunde schon Einzelwerte derselben
Messgröße aus Health Connect, `skipped` mit `hour_already_raw`.

## Sportarten

Zahlen aus der AndroidX-Bibliothek (`ExerciseSessionRecord`), am 28.12.2026 geprüft. Alles andere: `other`.

| Zahl | sport | Zahl | sport |
|---|---|---|---|
| 2 | badminton | 57, 56 | running |
| 5 | basketball | 58 | sailing |
| 8, 9 | cycling | 59 | diving |
| 10, 13, 36 | hiit | 39, 60 | skating |
| 11 | boxing | 61 | skiing |
| 16 | dance | 62 | snowboarding |
| 25 | elliptical | 64 | soccer |
| 32 | golf | 68, 69 | stairs |
| 33 | mindfulness | 70, 81 | strength |
| 35 | handball | 71 | stretching |
| 37 | hiking | 72 | surfing |
| 44 | martial_arts | 73, 74 | swimming |
| 46 | paddling | 75 | table_tennis |
| 48 | pilates | 76 | tennis |
| 51 | climbing | 78 | volleyball |
| 53, 54 | rowing | 79 | walking |
| | | 83 | yoga |
