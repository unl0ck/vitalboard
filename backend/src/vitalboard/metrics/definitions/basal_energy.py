from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="basal_energy",
    name="Ruheenergie",
    category=Category.ACTIVITY,
    unit="kcal",
    aggregation=Aggregation.SUM,
    valid=(0, 10000),
    apple="BasalEnergyBurned",
    hae="basal_energy_burned",
    explanation=Explanation(
        what="Energie, die dein Körper in Ruhe verbraucht.",
        how="Geschätzt aus Alter, Geschlecht, Größe und Gewicht, nicht gemessen.",
    ),
)
