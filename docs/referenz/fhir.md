# HL7 FHIR R4

FHIR ist der Austauschstandard im Gesundheitswesen. Wir importieren und exportieren **Observation**-
Ressourcen in einem **Bundle**. Kein FHIR-Server, keine Suche, keine anderen Ressourcen.

Systeme: LOINC `http://loinc.org` · UCUM `http://unitsofmeasure.org`

## Export: `GET /api/export/fhir?from=…&to=…`

`application/fhir+json`, als Datenstrom, damit der Speicher nicht vollläuft. Es werden **Tageswerte** aus
`daily` exportiert, bei Blutdruck, Gewicht und Blutzucker die Einzelwerte. Messgrößen ohne LOINC-Code
fehlen; das steht auch auf der Seite.

```json
{"resourceType": "Bundle", "type": "collection", "timestamp": "2026-01-10T09:00:00+01:00",
 "entry": [{"fullUrl": "urn:uuid:<uuid5 aus Messgröße und Zeit>", "resource": {
   "resourceType": "Observation", "status": "final",
   "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "vital-signs"}]}],
   "code": {"coding": [{"system": "http://loinc.org", "code": "29463-7"}], "text": "Gewicht"},
   "subject": {"display": "Anna"},
   "effectiveDateTime": "2026-01-05T07:30:00+01:00",
   "valueQuantity": {"value": 81.4, "unit": "kg", "system": "http://unitsofmeasure.org", "code": "kg"}}}]}
```

- Tageswerte: `effectiveDateTime` ist nur das Datum.
- `category`: `activity` für Bewegung und Schlaf, sonst `vital-signs`.
- Blutsauerstoff trägt zusätzlich `2708-6`, Ruhepuls zusätzlich `8867-4` (verlangen die Vitalzeichenprofile).
- Blutdruck ist **eine** Observation mit Code `85354-9` und zwei `component`-Einträgen (`8480-6`, `8462-4`).
- Beide Werte gehören zusammen, wenn Zeit und Quelle gleich sind. Fehlt ein Partner, einzeln ausgeben.

## Import: Datei `.json` über `/api/imports`

- Angenommen wird ein `Bundle` (jeder `type`) oder eine einzelne `Observation`. Höchstens 100 MB, mit Pydantic
  geprüft: nur benötigte Felder definieren, Rest ignorieren.
- `status` muss `final`, `amended` oder `corrected` sein. `entered-in-error` überspringen.
- Messgröße: erster LOINC-Code in `code.coding`, der in `by_loinc()` steht. Zusätzlich gelten diese
  Entsprechungen: `2708-6` → oxygen_saturation, `41950-7` → steps, `41979-6` → active_energy, `15074-8` → blood_glucose.
- Wert: `valueQuantity`, Einheit aus `code`, sonst `unit`, umgerechnet mit `convert`. Bei `component` dasselbe je Teil.
- Zeit: `effectiveDateTime`, `effectiveInstant` oder `effectivePeriod`. Nur ein Datum: 12 Uhr Ortszeit;
  bei `SUM`-Messgrößen als Tagessumme (`merged_day`). Nur Jahr oder Monat: ungültig.
- `external_id`: `fhir:<resource.id>`, wenn vorhanden. Quelle: `device.display`, sonst „FHIR-Import“.
- Schlafdauer (`93832-4`) lässt sich nicht als Phasen abbilden: überspringen und zählen.

**Rundlauf-Test:** Export eines Kontos in ein leeres Konto importieren. Gewicht, Blutdruck und Tagesschritte
müssen gleich sein.
