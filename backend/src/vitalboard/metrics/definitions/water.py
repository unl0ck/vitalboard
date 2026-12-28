from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="water",
    name="Wasser",
    category=Category.NUTRITION,
    unit="ml",
    aggregation=Aggregation.SUM,
    valid=(0, 20000),
    apple="DietaryWater",
    hae="dietary_water",
    manual=True,
    higher_is_better=True,
    explanation=Explanation(
        what="Getrunkenes Wasser.",
        how="Zählt nur, was du oder eine App einträgt.",
    ),
)
