from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="active_energy",
    name="Aktivitätsenergie",
    category=Category.ACTIVITY,
    unit="kcal",
    aggregation=Aggregation.SUM,
    valid=(0, 20000),
    apple="ActiveEnergyBurned",
    hae="active_energy",
    loinc="41981-2",
    ucum="kcal",
    higher_is_better=True,
    explanation=Explanation(
        what="Energie, die du durch Bewegung zusätzlich verbrauchst.",
        how="Geschätzt aus Bewegung, Puls und Körperdaten. Der Verlauf ist aussagekräftiger als der Einzelwert.",
    ),
)
