from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="flights_climbed",
    name="Stockwerke",
    category=Category.ACTIVITY,
    unit="Stockwerke",
    aggregation=Aggregation.SUM,
    valid=(0, 2000),
    apple="FlightsClimbed",
    hae="flights_climbed",
    loinc="100304-5",
    ucum="{flights}",
    higher_is_better=True,
    explanation=Explanation(
        what="Hinaufgestiegene Stockwerke.",
        how="Ein Luftdrucksensor erkennt Höhenunterschiede. Etwa drei Meter zählen als ein Stockwerk.",
    ),
)
