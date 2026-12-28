from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="dietary_energy",
    name="Nahrungsenergie",
    category=Category.NUTRITION,
    unit="kcal",
    aggregation=Aggregation.SUM,
    valid=(0, 20000),
    apple="DietaryEnergyConsumed",
    hae="dietary_energy_consumed",
    loinc="9052-2",
    ucum="kcal",
    manual=True,
    explanation=Explanation(
        what="Energie aus Essen und Trinken.",
        how="Zählt nur, was du oder eine App einträgt.",
    ),
)
