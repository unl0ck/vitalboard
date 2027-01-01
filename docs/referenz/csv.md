# CSV-Format

Für alle Quellen ohne eigenen Import. Kopfzeile Pflicht, Trennzeichen `,` oder `;`, UTF-8 (auch mit BOM).

```csv
metric,start,end,value,unit,source
body_mass,2026-01-05T07:30:00+01:00,,81.4,kg,Waage
water,2026-01-05T12:00:00,,250,ml,
```

| Spalte | Pflicht | Regel |
|---|---|---|
| metric | ja | `Metric.id`, Aggregation nicht `rings` |
| start | ja | ISO 8601. Ohne Zeitzone gilt `VITALBOARD_TIMEZONE` |
| end | nein | leer = `start` |
| value | ja | Punkt als Dezimalzeichen; bei Trennzeichen `;` ist auch ein Komma erlaubt |
| unit | nein | leer = Einheit der Messgröße, sonst `convert` |
| source | nein | leer = „CSV-Import“ |
| kind | nein | Art der Quelle (`SourceKind`). Leer = aus dem Namen bestimmt. Der Export füllt sie, damit beim Wiedereinlesen dieselben Tageswerte entstehen |

Falsche Kopfzeile: Import scheitert mit klarer Meldung. Einzelne falsche Zeilen zählen als `invalid`;
die ersten fünf Zeilennummern stehen in `result.invalid_lines`. Der Export nutzt dasselbe Format und
muss sich ohne Änderung wieder einlesen lassen.

Im Export beginnen Texte aus der Spalte `source`, die mit `=`, `+`, `-` oder `@` anfangen, mit einem
Apostroph. Sonst führt eine Tabellenkalkulation sie als Formel aus. Der Import entfernt ihn wieder.
