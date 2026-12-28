from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="dietary_carbohydrates",
    name="Kohlenhydrate",
    category=Category.NUTRITION,
    unit="g",
    aggregation=Aggregation.SUM,
    valid=(0, 2000),
    apple="DietaryCarbohydrates",
    hae="dietary_carbohydrates",
    explanation=Explanation(
        what="Kohlenhydrate aus dem Essen.",
        how="Zählt nur, was du oder eine App einträgt.",
    ),
)
