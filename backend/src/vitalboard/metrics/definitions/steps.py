from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="steps",
    name="Schritte",
    category=Category.ACTIVITY,
    unit="Schritte",
    aggregation=Aggregation.SUM,
    valid=(0, 200_000),
    apple="StepCount",
    hae="step_count",
    loinc="55423-8",
    ucum="{steps}",
    higher_is_better=True,
    explanation=Explanation(
        what="Die Zahl deiner Schritte an einem Tag.",
        how="iPhone und Uhr zählen mit Bewegungssensoren. Tragen beide mit, zählt jede "
        "Minute nur einmal, und zwar von der Uhr.",
    ),
)
