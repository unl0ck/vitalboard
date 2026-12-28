from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="dietary_protein",
    name="Eiweiß",
    category=Category.NUTRITION,
    unit="g",
    aggregation=Aggregation.SUM,
    valid=(0, 1000),
    apple="DietaryProtein",
    hae="dietary_protein",
    explanation=Explanation(
        what="Eiweiß aus dem Essen.",
        how="Zählt nur, was du oder eine App einträgt.",
    ),
)
