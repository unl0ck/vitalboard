from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="height",
    name="Größe",
    category=Category.BODY,
    unit="cm",
    aggregation=Aggregation.LATEST,
    valid=(30, 260),
    apple="Height",
    hae="height",
    loinc="8302-2",
    ucum="cm",
    manual=True,
    explanation=Explanation(
        what="Deine Körpergröße.",
        how="Von Hand eingetragen oder aus Apple Health übernommen.",
    ),
)
