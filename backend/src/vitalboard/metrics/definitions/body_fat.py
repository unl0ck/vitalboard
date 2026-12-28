from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="body_fat",
    name="Körperfett",
    category=Category.BODY,
    unit="%",
    aggregation=Aggregation.LATEST,
    decimals=1,
    valid=(1, 80),
    apple="BodyFatPercentage",
    hae="body_fat_percentage",
    loinc="41982-0",
    ucum="%",
    manual=True,
    explanation=Explanation(
        what="Der Anteil von Fett am Körpergewicht.",
        how="Waagen schätzen ihn über einen schwachen Strom. Trinken und Tageszeit beeinflussen das Ergebnis.",
    ),
)
