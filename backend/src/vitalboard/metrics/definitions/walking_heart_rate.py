from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="walking_heart_rate",
    name="Puls beim Gehen",
    category=Category.HEART,
    unit="bpm",
    aggregation=Aggregation.AVERAGE,
    valid=(30, 220),
    apple="WalkingHeartRateAverage",
    hae="walking_heart_rate_average",
    higher_is_better=False,
    explanation=Explanation(
        what="Dein durchschnittlicher Puls bei gleichmäßigem Gehen.",
        how="Die Uhr ermittelt ihn im Tagesverlauf. Mit besserer Ausdauer sinkt er oft.",
    ),
)
