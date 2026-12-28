from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="blood_glucose",
    name="Blutzucker",
    category=Category.VITALS,
    unit="mg/dl",
    aggregation=Aggregation.AVERAGE,
    valid=(10, 1000),
    apple="BloodGlucose",
    hae="blood_glucose",
    loinc="2339-0",
    ucum="mg/dL",
    manual=True,
    explanation=Explanation(
        what="Wie viel Zucker im Blut ist.",
        how="Der Wert hängt stark davon ab, wann du zuletzt gegessen hast.",
    ),
)
