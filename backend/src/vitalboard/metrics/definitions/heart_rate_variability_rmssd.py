from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="heart_rate_variability_rmssd",
    name="HRV (RMSSD)",
    category=Category.HEART,
    unit="ms",
    aggregation=Aggregation.AVERAGE,
    valid=(1, 400),
    higher_is_better=True,
    explanation=Explanation(
        what="Wie stark der Abstand zwischen zwei Herzschlägen schwankt (RMSSD).",
        how="Anderes Verfahren als bei der Apple Watch, die Zahlen sind nicht vergleichbar.",
    ),
)
