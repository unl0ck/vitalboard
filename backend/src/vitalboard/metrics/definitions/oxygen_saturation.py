from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="oxygen_saturation",
    name="Blutsauerstoff",
    category=Category.VITALS,
    unit="%",
    aggregation=Aggregation.AVERAGE,
    valid=(50, 100),
    apple="OxygenSaturation",
    hae="blood_oxygen_saturation",
    loinc="59408-5",
    ucum="%",
    manual=True,
    higher_is_better=True,
    explanation=Explanation(
        what="Anteil der roten Blutkörperchen, die Sauerstoff tragen.",
        how="Die Uhr misst mit Licht. Kälte, Bewegung und lockerer Sitz verfälschen den Wert.",
    ),
)
