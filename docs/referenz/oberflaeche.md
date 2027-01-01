# Oberfläche

Ruhig, hell, viel Weißraum, große Zahlen. Vertraut für Leute, die Apple Health kennen, aber **keine Kopie**:
keine Apple-Logos, keine SF Symbols, keine nachgebauten Bildschirme. Sprache Deutsch, Anrede „du“.
Keine Emojis.

## Farben

Als CSS-Variablen in `src/app/theme.css`, in Tailwind über `@theme inline` verfügbar. Dunkelmodus folgt dem
Gerät und lässt sich umstellen (`data-theme="light" | "dark"` am `<html>`).

| Variable | Hell | Dunkel | Verwendung |
|---|---|---|---|
| --page | #f9f9f9 | #0b0b0b | Hintergrund |
| --surface | #ffffff | #191919 | Karten, Diagramme |
| --ink | #191919 | #efefef | Text |
| --ink-2 | #666666 | #9c9c9c | Nebentext, Achsen |
| --grid | #e7e7e7 | #303030 | Gitterlinien |
| --axis | #c2c2c2 | #474747 | Grundlinie |
| --border | rgb(11 11 11 / .10) | rgb(255 255 255 / .10) | Kartenrand |
| --good | #006c10 | #53c556 | Text „besser“, immer mit Pfeil |
| --bad | #c53031 | #eb6263 | Text „schlechter“, Fehler, immer mit Symbol |

Jede Kategorie hat **eine** Farbe, überall dieselbe:

| Kategorie | Hell | Dunkel | Symbol (lucide) |
|---|---|---|---|
| activity | #f47230 | #e76624 | Flame |
| heart | #ec4647 | #eb6263 | Heart |
| sleep | #257de0 | #338ced | BedDouble |
| body | #ee7fac | #e24d8b | PersonStanding |
| vitals | #6a4ce2 | #9887ef | Activity |
| nutrition | #008a17 | #0aac23 | Apple |
| mind | #00b894 | #00a888 | Brain |
| hearing | #f2a600 | #d28e05 | Ear |

- **Ringe:** Bewegung = activity, Training = mind, Stehen = sleep. Hell und dunkel auf Unterscheidbarkeit
  bei Farbsehschwäche geprüft. Zahlen stehen immer daneben.
- **Schlafphasen**, hell und dunkel gleich, ebenfalls geprüft: Tief `#1757ac`, Kern `#338ced`, REM `#84b9f3`, wach
  Farbe activity, ohne Phasen Farbe sleep.
- **Text trägt nie die Datenfarbe.** Farbe steckt im Symbol oder im Punkt daneben.

## Maße

- Schrift: `system-ui, -apple-system, "Segoe UI", sans-serif`, keine Webfonts. Größen 13, 15, 17, 22, 28, 48 px.
  Große Zahlen 600; `tabular-nums` nur in Tabellen und Achsen.
- Abstände in Schritten von 4 px. Karten: Radius 20 px, Innenabstand 16 px (ab 640 px Breite 20 px), 1 px Rand, kein
  Schatten.
- Bedienelemente mindestens 44 × 44 px. Eingabefelder mindestens 16 px Schrift, sonst zoomt das iPhone.
- Bewegung höchstens 200 ms; bei `prefers-reduced-motion` keine.
- Umbruch: bis 767 px untere Leiste (Übersicht, Entdecken, Trainings, Daten, Profil), halbdurchsichtig mit
  `backdrop-blur` und `env(safe-area-inset-bottom)`; ab 768 px Seitenleiste links, Inhalt höchstens 1100 px breit.

## Seiten

| Adresse | Seite | Inhalt |
|---|---|---|
| /anmelden | Anmelden | Passkey-Knopf (wenn verfügbar), darunter Name und Passwort |
| /einladung#token | Einladung | Konto anlegen oder neues Passwort. Token sofort aus der Adresse entfernen |
| / | Übersicht | Ringe, angeheftete Karten, Hinweise, Alter der letzten Daten |
| /entdecken, /entdecken/:kategorie | Entdecken | Kategorien, alle Messgrößen mit Suche |
| /messwerte/:id | Messgröße | Zeitraum, Diagramm, Kennzahlen, Einordnung, Erklärung, Einträge |
| /trainings, /trainings/:id | Trainings | Liste je Monat; Details mit Pulsverlauf |
| /daten | Daten | Hochladen mit Fortschritt, letzte Importe, verbundene Apps, Export |
| /profil | Profil | Name, Farbschema, Passwort, Passkeys, Sitzungen, Daten löschen, Abmelden |
| /nutzer | Nutzer | nur Admin: Konten, Einladungen, Link für neues Passwort |
| /app-login/authorize | App verbinden | siehe `sync-iphone.md` |

**Zustände, die jede Seite braucht:** Laden (Platzhalter in gleicher Größe, nichts springt), leer (Satz, was
zu tun ist, mit Knopf), Fehler (Satz und „Erneut versuchen“). Beim Wechsel des Zeitraums bleibt das alte
Diagramm mit 50 % Deckkraft stehen, bis das neue da ist (`placeholderData: keepPreviousData`).

**Leere Übersicht:** „Noch keine Daten. Exportiere sie auf dem iPhone in Health über dein Profilbild → ‚Alle
Gesundheitsdaten exportieren‘ und lade die Datei hier hoch.“ mit Knopf „Datei hochladen“.

## Bausteine

`ui/`: `Button` (primary, secondary, danger) · `IconButton` · `Card` · `Field` (Beschriftung, Fehler, Hinweis) ·
`SegmentedControl` · `Dialog` (natives `<dialog>`) · `Toast` · `EmptyState` · `ErrorState` · `Skeleton` · `ListRow` ·
`CategoryIcon` · `Delta` (Pfeil, Zahl, Farbe nach `higher_is_better`) · `Progress`

`charts/`: `ChartFrame` · `BarChart` · `LineChart` · `RangeChart` (Minimum bis Maximum mit Mittelwert) · `StackedBarChart`
(Schlafphasen) · `SleepTimeline` · `Rings` · `Sparkline`

**`ui/` und `charts/` kennen keine Messgrößen**: keine Importe aus `metrics/` oder `features/`, keine Texte über
Gesundheit. Sie bekommen alles über Props.

## Regeln für Diagramme

1. Balken höchstens 24 px breit, oben 4 px Radius, unten gerade, dazwischen mindestens 2 px Lücke.
   Linien 2 px, rund. Punkte mindestens 8 px mit 2 px Rand in `--surface`.
2. Nur waagerechte Gitterlinien, 1 px, durchgezogen. Höchstens vier Beschriftungen mit runden Zahlen.
3. Balken beginnen immer bei 0. Linien und Bereiche dürfen einen Ausschnitt zeigen.
4. **Nie zwei Y-Achsen.**
5. Durchschnitt: gestrichelt (6 an, 4 aus), 1,5 px, `--ink-2`, mit Beschriftung „Ø 7.400“.
6. Fehlende Tage bleiben leer; Linien werden dort unterbrochen. Ausnahme: seltene Messungen (`latest`,
   etwa Gewicht) verbinden ihre Punkte.
7. Berühren, Zeigen und Pfeiltasten wählen einen Punkt. Der Wert erscheint über dem Diagramm an fester Stelle,
   damit der Finger ihn nicht verdeckt. Trefferfläche ist die ganze Spalte.
8. Bei mehreren Reihen immer eine Legende.
9. Jedes Diagramm hat einen Umschalter „Als Tabelle anzeigen“ mit denselben Werten.
10. SVG mit `role="img"` und einem Satz als `aria-label`, zum Beispiel „Schritte, letzte 7 Tage, Durchschnitt 7.400“.

**`ChartFrame`** misst die Breite mit `ResizeObserver`, zeichnet Achsen und Gitter und verwaltet die Auswahl. Alle
anderen Diagramme benutzen es, damit Tastatur, Tabelle und Beschriftung nur einmal existieren.

## Messgrößen im Frontend

Jede Messgröße funktioniert **ohne** Frontend-Code: Name, Einheit, Farbe und Erklärung kommen aus der API, das
Diagramm folgt aus `aggregation`. Eine Datei in `metrics/definitions/` ändert nur Abweichungen.

```ts
// metrics/types.ts
import type { LucideIcon } from "lucide-react";
import type { ComponentType } from "react";
import type { components } from "@/api/schema";

export type MetricInfo = components["schemas"]["MetricOut"];
export type OverviewMetric = components["schemas"]["OverviewMetric"];
export type Series = components["schemas"]["SeriesOut"];
export type Range = Series["range"];

export interface PreviewProps {
  metrics: MetricInfo[];
  data: OverviewMetric[];
}
export interface DetailProps {
  metrics: MetricInfo[];
  series: Series[];
}

export interface MetricView {
  /** Adresse und Schlüssel zum Anheften. */
  id: string;
  /** Messgrößen aus der API. Mehrere erscheinen als eine Karte, etwa beim Blutdruck. */
  metrics: [string, ...string[]];
  /** Nur nötig, wenn er vom Namen der ersten Messgröße abweicht. */
  name?: string;
  icon?: LucideIcon;
  Preview?: ComponentType<PreviewProps>;
  Chart?: ComponentType<DetailProps>;
  /** Zusatzbereich unter dem Diagramm. */
  Extra?: ComponentType<DetailProps>;
}

export const defineMetric = (view: MetricView): MetricView => view;
```

```ts
// metrics/registry.ts
import type { MetricInfo, MetricView } from "./types";

const modules = import.meta.glob<{ default: MetricView }>("./definitions/*.tsx", { eager: true });
const custom = Object.values(modules).map((module) => module.default);

/** Eigene Darstellungen zuerst, danach alle übrigen Messgrößen mit Standarddarstellung. */
export function buildViews(catalog: MetricInfo[]): MetricView[] {
  const known = new Set(catalog.map((metric) => metric.id));
  const views = custom.filter((view) => view.metrics.every((id) => known.has(id)));
  const covered = new Set(views.flatMap((view) => view.metrics));
  const rest = catalog
    .filter((metric) => !covered.has(metric.id))
    .map((metric): MetricView => ({ id: metric.id, metrics: [metric.id] }));
  return [...views, ...rest];
}
```

```tsx
// metrics/definitions/steps.tsx
import { Footprints } from "lucide-react";
import { defineMetric } from "../types";

export default defineMetric({ id: "steps", metrics: ["steps"], icon: Footprints });
```

| aggregation | Karte | Diagramm |
|---|---|---|
| sum | Balken, 7 Tage | `BarChart` mit Durchschnittslinie |
| average | Linie, 14 Tage | `RangeChart` |
| latest | Linie, 14 Tage | `LineChart` |
| sleep | gestapelte Balken, 7 Nächte | Tag: `SleepTimeline`, sonst `StackedBarChart` |
| rings | `Rings` | `Rings` und Balken je Ring |

**Dateien mit eigener Darstellung:** `steps`, `heart_rate`, `sleep`, `blood_pressure` (zwei Messgrößen, ein Diagramm),
`body_mass`, `activity_rings`, `workouts` gehört nicht dazu (eigene Seite). Alle anderen brauchen höchstens ein Symbol.

## Zahlen und Zeiten

Nur über `src/ui/format.ts` mit `Intl` und `de-DE`: `8.123 Schritte`, `81,4 kg`, Schlaf `7 Std. 24 Min.`, Daten
„Heute“, „Gestern“, sonst `Mo., 5. Januar`. Ortszeiten der API (`2026-01-05T08:00`) **nicht** in `new Date()` mit
Zeitzone umrechnen, sondern als Text zerlegen.

## Barrierefreiheit

Alles mit Tastatur bedienbar, sichtbarer Fokus, Kontrast mindestens 4,5:1 für Text, Formulare mit echten `<label>`,
Fehler mit `role="alert"`. Prüfung mit `@axe-core/playwright` in den Browser-Tests.
