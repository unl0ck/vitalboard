from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="sleep",
    name="Schlaf",
    category=Category.SLEEP,
    unit="h",
    aggregation=Aggregation.SLEEP,
    decimals=1,
    valid=(0, 5),
    apple="SleepAnalysis",
    hae="sleep_analysis",
    loinc="93832-4",
    ucum="h",
    higher_is_better=True,
    explanation=Explanation(
        what="Wie lange du geschlafen hast, ohne Wachzeiten.",
        how="Eine Nacht zählt zum Tag des Aufwachens. Uhren schätzen die Phasen aus Bewegung und Puls.",
    ),
)
