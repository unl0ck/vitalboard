from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="daylight",
    name="Zeit im Tageslicht",
    category=Category.MIND,
    unit="min",
    aggregation=Aggregation.SUM,
    valid=(0, 1440),
    apple="TimeInDaylight",
    hae="time_in_daylight",
    higher_is_better=True,
    explanation=Explanation(
        what="Zeit, die du im Tageslicht verbracht hast.",
        how="Der Lichtsensor der Uhr schätzt sie.",
    ),
)
