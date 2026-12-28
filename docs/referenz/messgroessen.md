# Messgrößen

Jede Zeile wird **eine Datei** `backend/src/vitalboard/metrics/definitions/<id>.py` nach dem Muster
von `steps.py`. `steps` und `resting_heart_rate` gibt es schon.

- **Apple:** Name ohne `HKQuantityTypeIdentifier` bzw. `HKCategoryTypeIdentifier`
- **HAE:** Name bei Health Auto Export und FreeReps
- **Art:** Wert aus `Aggregation`
- **±:** `higher_is_better`: ▲ `True`, ▼ `False`, – `None`
- **Hand:** `manual=True`, darf von Hand eingetragen werden
- `–` in einer Spalte bedeutet `None`

Die LOINC-Codes wurden am 28.12.2026 beim HL7-Terminologieserver geprüft. Keine weiteren Codes aus
dem Gedächtnis ergänzen.

## Bewegung (`activity`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| activity_rings | Aktivitätsringe | kcal | 0 | rings | 0–20000 | – | – | – | – | ▲ | |
| steps | Schritte | Schritte | 0 | sum | 0–200000 | StepCount | step_count | 55423-8 | {steps} | ▲ | |
| distance_walking_running | Strecke | km | 2 | sum | 0–300 | DistanceWalkingRunning | distance_walking_running | 55430-3 | km | ▲ | |
| distance_cycling | Radfahren | km | 2 | sum | 0–1000 | DistanceCycling | distance_cycling | – | – | ▲ | |
| flights_climbed | Stockwerke | Stockwerke | 0 | sum | 0–2000 | FlightsClimbed | flights_climbed | 100304-5 | {flights} | ▲ | |
| active_energy | Aktivitätsenergie | kcal | 0 | sum | 0–20000 | ActiveEnergyBurned | active_energy | 41981-2 | kcal | ▲ | |
| basal_energy | Ruheenergie | kcal | 0 | sum | 0–10000 | BasalEnergyBurned | basal_energy_burned | – | – | – | |
| exercise_minutes | Training | min | 0 | sum | 0–1440 | AppleExerciseTime | apple_exercise_time | 55411-3 | min | ▲ | |
| vo2_max | Cardiofitness | ml/kg/min | 1 | latest | 5–100 | VO2Max | vo2_max | 60842-2 | mL/kg/min | ▲ | |

## Herz (`heart`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| heart_rate | Puls | bpm | 0 | average | 20–260 | HeartRate | heart_rate | 8867-4 | /min | – | ja |
| resting_heart_rate | Ruhepuls | bpm | 0 | average | 20–200 | RestingHeartRate | resting_heart_rate | 40443-4 | /min | ▼ | |
| walking_heart_rate | Puls beim Gehen | bpm | 0 | average | 30–220 | WalkingHeartRateAverage | walking_heart_rate_average | – | – | ▼ | |
| heart_rate_variability | Herzfrequenzvariabilität | ms | 0 | average | 1–400 | HeartRateVariabilitySDNN | heart_rate_variability | 80404-7 | ms | ▲ | |
| heart_rate_variability_rmssd | HRV (RMSSD) | ms | 0 | average | 1–400 | – | – | – | – | ▲ | |
| heart_rate_recovery | Puls-Erholung | bpm | 0 | latest | 0–120 | HeartRateRecoveryOneMinute | heart_rate_recovery_one_minute | – | – | ▲ | |
| blood_pressure_systolic | Blutdruck systolisch | mmHg | 0 | average | 50–280 | BloodPressureSystolic | blood_pressure_systolic | 8480-6 | mm[Hg] | ▼ | ja |
| blood_pressure_diastolic | Blutdruck diastolisch | mmHg | 0 | average | 30–180 | BloodPressureDiastolic | blood_pressure_diastolic | 8462-4 | mm[Hg] | ▼ | ja |

SDNN (Apple) und RMSSD (Health Connect) sind verschiedene Rechenverfahren. Die Werte sind **nicht
vergleichbar** und bleiben deshalb getrennte Messgrößen.

## Schlaf (`sleep`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sleep | Schlaf | h | 1 | sleep | 0–5 | SleepAnalysis | sleep_analysis | 93832-4 | h | ▲ | |
| wrist_temperature | Handgelenktemperatur | °C | 2 | latest | 25–45 | AppleSleepingWristTemperature | apple_sleeping_wrist_temperature | – | – | – | |

`Gültig` meint bei `sleep` den Rohwert, also die Phase 0 bis 5. Beim FHIR-Export steht
93832-4 für die Schlafdauer aus `daily`.

## Körper (`body`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| body_mass | Gewicht | kg | 1 | latest | 1–500 | BodyMass | weight_body_mass | 29463-7 | kg | – | ja |
| body_mass_index | BMI | kg/m² | 1 | latest | 5–120 | BodyMassIndex | body_mass_index | 39156-5 | kg/m2 | – | |
| body_fat | Körperfett | % | 1 | latest | 1–80 | BodyFatPercentage | body_fat_percentage | 41982-0 | % | – | ja |
| lean_body_mass | Magermasse | kg | 1 | latest | 1–250 | LeanBodyMass | lean_body_mass | 91557-9 | kg | – | |
| height | Größe | cm | 0 | latest | 30–260 | Height | height | 8302-2 | cm | – | ja |
| waist | Taillenumfang | cm | 0 | latest | 20–300 | WaistCircumference | waist_circumference | 8280-0 | cm | – | ja |

## Vitalwerte (`vitals`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| oxygen_saturation | Blutsauerstoff | % | 0 | average | 50–100 | OxygenSaturation | blood_oxygen_saturation | 59408-5 | % | ▲ | ja |
| respiratory_rate | Atemfrequenz | /min | 1 | average | 4–70 | RespiratoryRate | respiratory_rate | 9279-1 | /min | – | |
| body_temperature | Körpertemperatur | °C | 1 | average | 30–45 | BodyTemperature | body_temperature | 8310-5 | Cel | – | ja |
| blood_glucose | Blutzucker | mg/dl | 0 | average | 10–1000 | BloodGlucose | blood_glucose | 2339-0 | mg/dL | – | ja |

## Ernährung (`nutrition`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| water | Wasser | ml | 0 | sum | 0–20000 | DietaryWater | dietary_water | – | – | ▲ | ja |
| dietary_energy | Nahrungsenergie | kcal | 0 | sum | 0–20000 | DietaryEnergyConsumed | dietary_energy_consumed | 9052-2 | kcal | – | ja |
| dietary_protein | Eiweiß | g | 0 | sum | 0–1000 | DietaryProtein | dietary_protein | – | – | – | |
| dietary_carbohydrates | Kohlenhydrate | g | 0 | sum | 0–2000 | DietaryCarbohydrates | dietary_carbohydrates | – | – | – | |
| dietary_fat | Fett | g | 0 | sum | 0–1000 | DietaryFatTotal | dietary_fat_total | – | – | – | |
| caffeine | Koffein | mg | 0 | sum | 0–5000 | DietaryCaffeine | dietary_caffeine | – | – | ▼ | ja |

## Achtsamkeit (`mind`) und Hören (`hearing`)

| id | Name | Einheit | St. | Art | Gültig | Apple | HAE | LOINC | UCUM | ± | Hand |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mindful_minutes | Achtsamkeit | min | 0 | sum | 0–1440 | MindfulSession | mindful_minutes | – | – | ▲ | ja |
| daylight | Zeit im Tageslicht | min | 0 | sum | 0–1440 | TimeInDaylight | time_in_daylight | – | – | ▲ | |
| headphone_audio | Kopfhörerlautstärke | dB | 0 | average | 0–140 | HeadphoneAudioExposure | headphone_audio_exposure | – | – | ▼ | |
| environmental_audio | Umgebungslautstärke | dB | 0 | average | 0–140 | EnvironmentalAudioExposure | environmental_audio_exposure | – | – | ▼ | |

`mindful_minutes`: `value` ist die Dauer der Sitzung in Minuten.

## Erklärungen

Diese Texte kommen in `Explanation(what, how)`. Weitere Aussagen nur mit Quelle ergänzen.

| id | what | how |
|---|---|---|
| activity_rings | Bewegung, Training und Stehen gemessen an deinen Tageszielen. | Die Apple Watch berechnet die Ringe selbst. Vitalboard übernimmt sie unverändert. |
| distance_walking_running | Die Strecke, die du gegangen und gelaufen bist. | Berechnet aus Schritten, Schrittlänge und, wenn verfügbar, GPS. |
| distance_cycling | Die Strecke, die du mit dem Rad gefahren bist. | Gemessen per GPS oder von einem Radsensor während eines Trainings. |
| flights_climbed | Hinaufgestiegene Stockwerke. | Ein Luftdrucksensor erkennt Höhenunterschiede. Etwa drei Meter zählen als ein Stockwerk. |
| active_energy | Energie, die du durch Bewegung zusätzlich verbrauchst. | Geschätzt aus Bewegung, Puls und Körperdaten. Der Verlauf ist aussagekräftiger als der Einzelwert. |
| basal_energy | Energie, die dein Körper in Ruhe verbraucht. | Geschätzt aus Alter, Geschlecht, Größe und Gewicht, nicht gemessen. |
| exercise_minutes | Minuten, in denen du dich mindestens so anstrengst wie beim zügigen Gehen. | Die Uhr erkennt sie an Puls und Bewegung. |
| vo2_max | Wie viel Sauerstoff dein Körper bei voller Belastung höchstens aufnimmt. Ein Maß für Ausdauer. | Geschätzt aus Puls und Tempo beim Gehen, Laufen oder Wandern im Freien. |
| heart_rate | Wie oft dein Herz pro Minute schlägt. | Der Tageswert ist das Mittel der Stundenmittel, damit häufige Messungen beim Training nicht überwiegen. |
| walking_heart_rate | Dein durchschnittlicher Puls bei gleichmäßigem Gehen. | Die Uhr ermittelt ihn im Tagesverlauf. Mit besserer Ausdauer sinkt er oft. |
| heart_rate_variability | Wie stark der Abstand zwischen zwei Herzschlägen schwankt (SDNN). | Der Wert ist sehr persönlich. Vergleiche ihn nur mit deinem eigenen Verlauf, nicht mit anderen. |
| heart_rate_variability_rmssd | Wie stark der Abstand zwischen zwei Herzschlägen schwankt (RMSSD). | Anderes Verfahren als bei der Apple Watch, die Zahlen sind nicht vergleichbar. |
| heart_rate_recovery | Wie viele Schläge dein Puls in der ersten Minute nach dem Training sinkt. | Gemessen am Ende eines Trainings. |
| blood_pressure_systolic | Der Druck in den Arterien, wenn das Herz pumpt. | Miss sitzend nach fünf Minuten Ruhe und immer am selben Arm. |
| blood_pressure_diastolic | Der Druck in den Arterien, wenn sich das Herz füllt. | Miss sitzend nach fünf Minuten Ruhe und immer am selben Arm. |
| sleep | Wie lange du geschlafen hast, ohne Wachzeiten. | Eine Nacht zählt zum Tag des Aufwachens. Uhren schätzen die Phasen aus Bewegung und Puls. |
| wrist_temperature | Die Temperatur am Handgelenk während du schläfst. | Wichtig ist die Abweichung von deinem üblichen Wert, nicht die Zahl selbst. |
| body_mass | Dein Körpergewicht. | Schwankungen von ein bis zwei Kilo am Tag sind normal. Achte auf den Trend. |
| body_mass_index | Gewicht im Verhältnis zur Körpergröße. | Der BMI unterscheidet nicht zwischen Muskeln und Fett. |
| body_fat | Der Anteil von Fett am Körpergewicht. | Waagen schätzen ihn über einen schwachen Strom. Trinken und Tageszeit beeinflussen das Ergebnis. |
| lean_body_mass | Körpergewicht ohne Fett. | Berechnet aus Gewicht und Körperfettanteil. |
| height | Deine Körpergröße. | Von Hand eingetragen oder aus Apple Health übernommen. |
| waist | Der Umfang deiner Taille. | Miss im Stehen nach dem Ausatmen auf Höhe des Bauchnabels. |
| oxygen_saturation | Anteil der roten Blutkörperchen, die Sauerstoff tragen. | Die Uhr misst mit Licht. Kälte, Bewegung und lockerer Sitz verfälschen den Wert. |
| respiratory_rate | Atemzüge pro Minute, meist im Schlaf gemessen. | Die Uhr leitet sie aus kleinen Bewegungen ab. |
| body_temperature | Deine Körpertemperatur. | Der Messort macht einen Unterschied von bis zu einem Grad. |
| blood_glucose | Wie viel Zucker im Blut ist. | Der Wert hängt stark davon ab, wann du zuletzt gegessen hast. |
| water | Getrunkenes Wasser. | Zählt nur, was du oder eine App einträgt. |
| dietary_energy | Energie aus Essen und Trinken. | Zählt nur, was du oder eine App einträgt. |
| dietary_protein | Eiweiß aus dem Essen. | Zählt nur, was du oder eine App einträgt. |
| dietary_carbohydrates | Kohlenhydrate aus dem Essen. | Zählt nur, was du oder eine App einträgt. |
| dietary_fat | Fett aus dem Essen. | Zählt nur, was du oder eine App einträgt. |
| caffeine | Aufgenommenes Koffein. | Zählt nur, was du oder eine App einträgt. |
| mindful_minutes | Zeit für Meditation, Atemübungen und Ähnliches. | Kommt aus Achtsamkeits-Apps oder wird von Hand eingetragen. |
| daylight | Zeit, die du im Tageslicht verbracht hast. | Der Lichtsensor der Uhr schätzt sie. |
| headphone_audio | Durchschnittliche Lautstärke deiner Kopfhörer. | Das iPhone berechnet sie für unterstützte Kopfhörer. |
| environmental_audio | Durchschnittliche Lautstärke deiner Umgebung. | Das Mikrofon der Uhr misst nur den Pegel. |

### Orientierungsbereiche

Nur diese Bereiche eintragen. Sie gelten für gesunde Erwachsene und werden immer mit Quelle und
dem Satz „Orientierung, keine Diagnose“ angezeigt.

| id | Bereiche (Name: low bis high) | Quelle |
|---|---|---|
| resting_heart_rate | Üblich bei Erwachsenen: 60–100 | American Heart Association (vorhanden) |
| blood_pressure_systolic | Nicht erhöht: –120 · Erhöht: 120–140 · Hoch: 140– | ESC 2024, <https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Elevated-Blood-Pressure-and-Hypertension> |
| blood_pressure_diastolic | Nicht erhöht: –70 · Erhöht: 70–90 · Hoch: 90– | wie oben |
| body_mass_index | Übergewicht: 25–30 · Adipositas: 30– | WHO, <https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight> |
| caffeine | Unbedenklich für gesunde Erwachsene: –400 | EFSA, <https://www.efsa.europa.eu/en/topics/topic/caffeine> |

Als Satz in `how`, nicht als Bereich, weil sie sich auf eine Woche beziehen:

- `exercise_minutes`: „Die WHO empfiehlt mindestens 150 Minuten mäßige Bewegung pro Woche.“ Quelle:
  <https://www.who.int/news-room/fact-sheets/detail/physical-activity>
- `headphone_audio`: „Laut WHO sind 80 dB bis zu 40 Stunden pro Woche unbedenklich.“ Quelle:
  <https://www.who.int/news-room/questions-and-answers/item/deafness-and-hearing-loss-safe-listening>

## Einheiten: metrics/units.py

`def convert(value: float, unit: str, metric: Metric) -> float | None` rechnet in `Metric.unit` um.
Gleiche Einheit: Wert unverändert. Unbekannte Kombination: `None`, der Wert wird als ungültig gezählt.

| Ziel | Faktor je Quelleinheit |
|---|---|
| Schritte, Stockwerke | `count` 1 |
| km | `km` 1 · `m` 0,001 · `mi` 1,609344 · `yd` 0,0009144 |
| kcal | `kcal` 1 · `Cal` 1 · `kJ` 0,2390057 · `cal` 0,001 |
| min | `min` 1 · `s` 1/60 · `hr` 60 · `h` 60 |
| bpm, /min | `count/min` 1 · `bpm` 1 · `breaths/min` 1 · `/min` 1 · `count/s` 60 |
| ms | `ms` 1 · `s` 1000 |
| kg | `kg` 1 · `g` 0,001 · `lb` 0,45359237 · `st` 6,35029318 |
| kg/m² | `count` 1 · `kg/m2` 1 |
| cm | `cm` 1 · `m` 100 · `ft` 30,48 · `in` 2,54 · `mm` 0,1 |
| % | `%` 1 |
| °C | `degC` 1 · `°C` 1 · `Cel` 1 · `degF`, `°F`: (x − 32) · 5/9 |
| mg/dl | `mg/dL` 1 · `mg/dl` 1 · `mmol/L` 18,0156 · `mmol<180.1558800000541>/L` 18,0156 |
| ml | `mL` 1 · `ml` 1 · `L` 1000 · `l` 1000 · `fl_oz_us` 29,5735 |
| g | `g` 1 · `mg` 0,001 |
| mg | `mg` 1 · `g` 1000 · `mcg` 0,001 |
| dB | `dBASPL` 1 · `dB` 1 |
| mmHg | `mmHg` 1 · `mm[Hg]` 1 · `kPa` 7,50062 |
| ml/kg/min | `mL/min·kg` 1 · `mL/kg/min` 1 · `mL/kg·min` 1 · `ml/(kg·min)` 1 |

**Falle bei Prozent:** Apple-Export und FreeReps liefern Anteile (`0.97` mit Einheit `%`), Health
Auto Export liefert Prozent (`97`). Die Umrechnung ×100 macht der jeweilige Parser, nicht `convert`.
