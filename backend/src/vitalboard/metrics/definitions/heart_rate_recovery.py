from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="heart_rate_recovery",
    name="Puls-Erholung",
    category=Category.HEART,
    unit="bpm",
    aggregation=Aggregation.LATEST,
    valid=(0, 120),
    apple="HeartRateRecoveryOneMinute",
    hae="heart_rate_recovery_one_minute",
    higher_is_better=True,
    explanation=Explanation(
        what="Wie viele Schläge dein Puls in der ersten Minute nach dem Training sinkt.",
        how="Gemessen am Ende eines Trainings.",
    ),
)
