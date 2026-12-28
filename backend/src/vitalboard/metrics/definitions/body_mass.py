from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="body_mass",
    name="Gewicht",
    category=Category.BODY,
    unit="kg",
    aggregation=Aggregation.LATEST,
    decimals=1,
    valid=(1, 500),
    apple="BodyMass",
    hae="weight_body_mass",
    loinc="29463-7",
    ucum="kg",
    manual=True,
    explanation=Explanation(
        what="Dein Körpergewicht.",
        how="Schwankungen von ein bis zwei Kilo am Tag sind normal. Achte auf den Trend.",
    ),
)
