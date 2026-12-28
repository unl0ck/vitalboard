# Apple-Health-Export

So entsteht die Datei: iPhone → Health → Profilbild → „Alle Gesundheitsdaten exportieren“.

## Aufbau

`export.zip` enthält den Ordner `apple_health_export/` mit:

| Datei | Verwendung |
|---|---|
| `export.xml`, je nach Sprache z. B. `Export.xml` | **lesen**, oft mehrere Hundert MB groß |
| `export_cda.xml` | ignorieren |
| `workout-routes/*.gpx`, `electrocardiograms/*.csv` | ignorieren (später möglich) |

**Datei finden:** Einträge auf `.xml`, deren Name nicht `cda` enthält; davon der größte. Auch eine
einzeln hochgeladene `export.xml` muss funktionieren.

## Inhalt

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [ … über hundert Zeilen … ]>
<HealthData locale="de_DE">
 <ExportDate value="2026-01-10 09:00:00 +0100"/>
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="Apple Watch" sourceVersion="11.2"
   device="&lt;&lt;HKDevice: 0x1&gt;, name:Apple Watch, model:Watch, hardware:Watch7,1&gt;"
   unit="count" creationDate="…" startDate="2026-01-05 08:00:00 +0100"
   endDate="2026-01-05 08:10:00 +0100" value="812"/>
 <Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Apple Watch"
   startDate="…" endDate="…" value="HKCategoryValueSleepAnalysisAsleepCore"/>
 <Correlation type="HKCorrelationTypeIdentifierBloodPressure" …>
  <Record …/>          <!-- steht zusätzlich auf oberster Ebene: hier überspringen -->
 </Correlation>
 <Workout workoutActivityType="HKWorkoutActivityTypeRunning" duration="30.5" durationUnit="min"
   sourceName="Apple Watch" startDate="…" endDate="…">
  <WorkoutStatistics type="HKQuantityTypeIdentifierActiveEnergyBurned" sum="310" unit="kcal"/>
  <WorkoutStatistics type="HKQuantityTypeIdentifierDistanceWalkingRunning" sum="5.1" unit="km"/>
  <WorkoutStatistics type="HKQuantityTypeIdentifierHeartRate" average="150" minimum="95"
    maximum="172" unit="count/min"/>
 </Workout>
 <ActivitySummary dateComponents="2026-01-05" activeEnergyBurned="512" activeEnergyBurnedGoal="500"
   activeEnergyBurnedUnit="kcal" appleExerciseTime="35" appleExerciseTimeGoal="30"
   appleStandHours="12" appleStandHoursGoal="12"/>
</HealthData>
```

Ältere Exporte haben Energie und Strecke direkt am `Workout`: `totalEnergyBurned` mit
`totalEnergyBurnedUnit`, `totalDistance` mit `totalDistanceUnit`. Beides unterstützen;
`WorkoutStatistics` hat Vorrang.

## Fallen

1. **DTD.** Manche iOS-Versionen schreiben eine fehlerhafte DTD, an der XML-Parser scheitern. Außerdem
   sind DTDs der Weg für Angriffe mit Entities. Deshalb: DTD **vor** dem Parser herausschneiden und
   jede weitere ablehnen.
2. **Größe.** Nie `ElementTree.parse` benutzen. `expat` liest stückweise mit gleichbleibendem Speicher.
3. **Doppelte Blutdruckwerte** innerhalb von `Correlation`.
4. **Prozent** steht als Anteil da: `value="0.97" unit="%"`. Mal 100 nehmen.
5. **Schlaf** hat keinen Zahlenwert, sondern Namen. Alte Exporte kennen nur `…Asleep`.
6. **Achtsamkeit** hat keinen Wert. Es zählt die Dauer in Minuten.

## Schlafphasen

| Endung nach `HKCategoryValueSleepAnalysis` | `Stage` |
|---|---|
| InBed | 0 |
| Asleep, AsleepUnspecified | 1 |
| Awake | 2 |
| AsleepCore | 3 |
| AsleepDeep | 4 |
| AsleepREM | 5 |

## Sportarten

Präfix `HKWorkoutActivityType` entfernen, dann zuordnen. Alles andere wird `other`.

| Apple | sport |
|---|---|
| Walking, WheelchairWalkPace | walking |
| Running, WheelchairRunPace, TrackAndField | running |
| Cycling, HandCycling | cycling |
| Hiking | hiking |
| Swimming, WaterFitness | swimming |
| Rowing | rowing |
| Elliptical | elliptical |
| Stairs, StairClimbing, StepTraining | stairs |
| TraditionalStrengthTraining, FunctionalStrengthTraining, CoreTraining | strength |
| HighIntensityIntervalTraining, CrossTraining, MixedCardio, JumpRope | hiit |
| Yoga | yoga |
| Pilates, Barre | pilates |
| Dance, SocialDance, CardioDance, DanceInspiredTraining | dance |
| Soccer, Basketball, Tennis, TableTennis, Badminton, Volleyball, Handball, Golf | gleichnamig, `table_tennis` mit Unterstrich |
| DownhillSkiing, CrossCountrySkiing, SnowSports | skiing |
| Snowboarding | snowboarding |
| SkatingSports | skating |
| Climbing | climbing |
| MartialArts, TaiChi, Wrestling | martial_arts |
| Boxing, Kickboxing | boxing |
| Flexibility, Cooldown, PreparationAndRecovery | stretching |
| MindAndBody | mindfulness |
| PaddleSports | paddling |
| SurfingSports | surfing |
| Sailing | sailing |
| UnderwaterDiving | diving |

## Lesen: geprüfter Kern

Dieser Teil ist getestet und kommt unverändert nach `imports/parsers/xml_stream.py`. Er liefert die
Elemente mit ihren Attributen und kümmert sich um ZIP, DTD, Größenlimit und Speicher.

```python
# datei: xml_stream.py
"""Liest das XML eines Apple-Exports stückweise und mit gleichbleibendem Speicher."""

import re
import zipfile
import zlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO
from xml.parsers import expat

CHUNK = 1024 * 1024
MAX_HEADER = 1024 * 1024
DOCTYPE = re.compile(rb"<!DOCTYPE[^\[>]*(\[.*?\]\s*)?>", re.DOTALL)


class InvalidFileError(Exception):
    """Fehler, dessen Text der Person angezeigt werden darf."""


@contextmanager
def open_export(path: Path) -> Iterator[tuple[IO[bytes], int]]:
    """Öffnet export.zip oder export.xml. Liefert Datenstrom und entpackte Größe."""
    if not zipfile.is_zipfile(path):
        with path.open("rb") as file:
            yield file, path.stat().st_size
        return
    with zipfile.ZipFile(path) as archive:
        names = [
            info
            for info in archive.infolist()
            if info.filename.lower().endswith(".xml") and "cda" not in info.filename.lower()
        ]
        if not names:
            raise InvalidFileError("Im ZIP fehlt die Datei export.xml")
        biggest = max(names, key=lambda info: info.file_size)
        with archive.open(biggest) as file:
            yield file, biggest.file_size


def without_doctype(head: bytes) -> bytes:
    if b"<!DOCTYPE" not in head:
        return head
    cleaned, count = DOCTYPE.subn(b"", head, count=1)
    if not count:
        raise InvalidFileError("Der Kopf der XML-Datei ist unvollständig")
    return cleaned


def parse_elements(
    path: Path,
    on_start: Callable[[str, dict[str, str]], None],
    on_end: Callable[[str], None],
    on_progress: Callable[[int], None],
    max_bytes: int,
) -> None:
    """Ruft on_start und on_end je Element auf, on_progress mit 0 bis 100."""

    def reject(*_: object) -> None:
        raise InvalidFileError("Die XML-Datei enthält nicht erlaubte Definitionen")

    parser = expat.ParserCreate()
    parser.StartElementHandler = on_start
    parser.EndElementHandler = on_end
    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject

    try:
        with open_export(path) as (file, size):
            head = b""
            # Der Kopf muss vollständig vorliegen, bevor die DTD entfernt werden kann.
            while b"<HealthData" not in head:
                chunk = file.read(CHUNK)
                head += chunk
                if not chunk or len(head) > MAX_HEADER + CHUNK:
                    raise InvalidFileError("Das ist kein Export aus Apple Health")
            read = len(head)
            parser.Parse(without_doctype(head), False)
            while chunk := file.read(CHUNK):
                read += len(chunk)
                if read > max_bytes:
                    raise InvalidFileError("Die entpackte Datei ist zu groß")
                parser.Parse(chunk, False)
                on_progress(min(99, read * 100 // max(size, 1)))
            parser.Parse(b"", True)
    except expat.ExpatError as error:
        raise InvalidFileError(f"Die XML-Datei ist beschädigt (Zeile {error.lineno})") from error
    except (
        zipfile.BadZipFile,
        zlib.error,
        EOFError,
        NotImplementedError,
        RuntimeError,
    ) as error:
        raise InvalidFileError("Die ZIP-Datei ist beschädigt oder verschlüsselt") from error
```

Datum schnell lesen (`2026-01-05 08:00:00 +0100`): `datetime.fromisoformat(text[:19] + text[20:])`.

## Darauf aufbauen: imports/parsers/apple_health.py

- `on_start("Record")`: überspringen, wenn wir in einer `Correlation` sind. Typ-Präfix entfernen und in
  `by_apple_type()` suchen. Unbekannt → in `skipped_types` zählen. Bekannt → `SampleRow`.
- `on_start("Workout")` merkt sich das Training, `WorkoutStatistics` ergänzt es, `on_end("Workout")`
  gibt es aus.
- `on_start("ActivitySummary")` → `RingsRow`. Ohne Bewegungsziel (0 oder fehlend) auslassen.
- Fehlerhafte einzelne Einträge zählen als `invalid` und brechen den Import **nicht** ab.
- Alle 20.000 Zeilen an den Writer übergeben.
