from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="heart_rate_variability",
    name="Herzfrequenzvariabilität",
    category=Category.HEART,
    unit="ms",
    aggregation=Aggregation.AVERAGE,
    valid=(1, 400),
    apple="HeartRateVariabilitySDNN",
    hae="heart_rate_variability",
    loinc="80404-7",
    ucum="ms",
    higher_is_better=True,
    explanation=Explanation(
        what="Wie stark der Abstand zwischen zwei Herzschlägen schwankt (SDNN).",
        how="Der Wert ist sehr persönlich. Vergleiche ihn nur mit deinem eigenen Verlauf, nicht mit anderen.",
    ),
)
