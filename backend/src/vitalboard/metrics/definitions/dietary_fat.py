from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="dietary_fat",
    name="Fett",
    category=Category.NUTRITION,
    unit="g",
    aggregation=Aggregation.SUM,
    valid=(0, 1000),
    apple="DietaryFatTotal",
    hae="dietary_fat_total",
    explanation=Explanation(
        what="Fett aus dem Essen.",
        how="Zählt nur, was du oder eine App einträgt.",
    ),
)
