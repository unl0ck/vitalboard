from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="waist",
    name="Taillenumfang",
    category=Category.BODY,
    unit="cm",
    aggregation=Aggregation.LATEST,
    valid=(20, 300),
    apple="WaistCircumference",
    hae="waist_circumference",
    loinc="8280-0",
    ucum="cm",
    manual=True,
    explanation=Explanation(
        what="Der Umfang deiner Taille.",
        how="Miss im Stehen nach dem Ausatmen auf Höhe des Bauchnabels.",
    ),
)
