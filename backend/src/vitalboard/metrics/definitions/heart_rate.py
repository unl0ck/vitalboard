from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="heart_rate",
    name="Puls",
    category=Category.HEART,
    unit="bpm",
    aggregation=Aggregation.AVERAGE,
    valid=(20, 260),
    apple="HeartRate",
    hae="heart_rate",
    loinc="8867-4",
    ucum="/min",
    manual=True,
    explanation=Explanation(
        what="Wie oft dein Herz pro Minute schlägt.",
        how="Der Tageswert ist das Mittel der Stundenmittel, damit häufige Messungen beim Training nicht überwiegen.",
    ),
)
