from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="activity_rings",
    name="Aktivitätsringe",
    category=Category.ACTIVITY,
    unit="kcal",
    aggregation=Aggregation.RINGS,
    valid=(0, 20000),
    higher_is_better=True,
    explanation=Explanation(
        what="Bewegung, Training und Stehen gemessen an deinen Tageszielen.",
        how="Die Apple Watch berechnet die Ringe selbst. Vitalboard übernimmt sie unverändert.",
    ),
)
