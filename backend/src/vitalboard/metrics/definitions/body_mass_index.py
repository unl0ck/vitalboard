from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric, Range

METRIC = Metric(
    id="body_mass_index",
    name="BMI",
    category=Category.BODY,
    unit="kg/m²",
    aggregation=Aggregation.LATEST,
    decimals=1,
    valid=(5, 120),
    apple="BodyMassIndex",
    hae="body_mass_index",
    loinc="39156-5",
    ucum="kg/m2",
    explanation=Explanation(
        what="Gewicht im Verhältnis zur Körpergröße.",
        how="Der BMI unterscheidet nicht zwischen Muskeln und Fett.",
        ranges=(
            Range("Übergewicht", 25, 30),
            Range("Adipositas", 30, None),
        ),
        source_name="WHO",
        source_url="https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight",
    ),
)
