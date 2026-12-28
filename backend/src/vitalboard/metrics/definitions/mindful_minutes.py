from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="mindful_minutes",
    name="Achtsamkeit",
    category=Category.MIND,
    unit="min",
    aggregation=Aggregation.SUM,
    valid=(0, 1440),
    apple="MindfulSession",
    hae="mindful_minutes",
    manual=True,
    higher_is_better=True,
    explanation=Explanation(
        what="Zeit für Meditation, Atemübungen und Ähnliches.",
        how="Kommt aus Achtsamkeits-Apps oder wird von Hand eingetragen.",
    ),
)
