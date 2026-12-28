"""Bauplan einer Messgröße. Jede Datei in definitions/ liefert genau eine."""

from dataclasses import dataclass
from enum import StrEnum


class Category(StrEnum):
    ACTIVITY = "activity"
    HEART = "heart"
    SLEEP = "sleep"
    BODY = "body"
    VITALS = "vitals"
    NUTRITION = "nutrition"
    MIND = "mind"
    HEARING = "hearing"


class Aggregation(StrEnum):
    """Wie aus Einzelwerten ein Tageswert wird."""

    SUM = "sum"  # Schritte: überlappende Quellen zählen nur einmal
    AVERAGE = "average"  # Puls: Mittel der Stundenmittel
    LATEST = "latest"  # Gewicht: letzter Wert des Tages
    SLEEP = "sleep"  # Schlafphasen einer Nacht
    RINGS = "rings"  # fertige Tageszusammenfassung von Apple


@dataclass(frozen=True, slots=True)
class Range:
    """Orientierungsbereich. Grenzen: low <= Wert < high, None ist offen."""

    label: str
    low: float | None
    high: float | None


@dataclass(frozen=True, slots=True)
class Explanation:
    what: str
    how: str
    ranges: tuple[Range, ...] = ()
    source_name: str | None = None
    source_url: str | None = None


@dataclass(frozen=True, slots=True)
class Metric:
    id: str
    name: str
    category: Category
    unit: str
    aggregation: Aggregation
    explanation: Explanation
    decimals: int = 0
    # Plausible Grenzen in der eigenen Einheit. Werte außerhalb werden verworfen.
    valid: tuple[float, float] = (0, 1_000_000)
    # Kurzer HealthKit-Name ohne das Präfix HKQuantityTypeIdentifier.
    apple: str | None = None
    # Name bei Health Auto Export und FreeReps.
    hae: str | None = None
    loinc: str | None = None
    # Einheit nach UCUM für FHIR.
    ucum: str | None = None
    # Darf von Hand eingetragen werden.
    manual: bool = False
    # True: mehr ist besser, False: weniger ist besser, None: keine Wertung.
    higher_is_better: bool | None = None
