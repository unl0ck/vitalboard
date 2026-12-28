from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="distance_walking_running",
    name="Strecke",
    category=Category.ACTIVITY,
    unit="km",
    aggregation=Aggregation.SUM,
    decimals=2,
    valid=(0, 300),
    apple="DistanceWalkingRunning",
    hae="distance_walking_running",
    loinc="55430-3",
    ucum="km",
    higher_is_better=True,
    explanation=Explanation(
        what="Die Strecke, die du gegangen und gelaufen bist.",
        how="Berechnet aus Schritten, Schrittlänge und, wenn verfügbar, GPS.",
    ),
)
