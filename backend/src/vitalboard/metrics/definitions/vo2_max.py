from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="vo2_max",
    name="Cardiofitness",
    category=Category.ACTIVITY,
    unit="ml/kg/min",
    aggregation=Aggregation.LATEST,
    decimals=1,
    valid=(5, 100),
    apple="VO2Max",
    hae="vo2_max",
    loinc="60842-2",
    ucum="mL/kg/min",
    higher_is_better=True,
    explanation=Explanation(
        what="Wie viel Sauerstoff dein Körper bei voller Belastung höchstens aufnimmt. Ein Maß für Ausdauer.",
        how="Geschätzt aus Puls und Tempo beim Gehen, Laufen oder Wandern im Freien.",
    ),
)
