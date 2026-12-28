from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="lean_body_mass",
    name="Magermasse",
    category=Category.BODY,
    unit="kg",
    aggregation=Aggregation.LATEST,
    decimals=1,
    valid=(1, 250),
    apple="LeanBodyMass",
    hae="lean_body_mass",
    loinc="91557-9",
    ucum="kg",
    explanation=Explanation(
        what="Körpergewicht ohne Fett.",
        how="Berechnet aus Gewicht und Körperfettanteil.",
    ),
)
