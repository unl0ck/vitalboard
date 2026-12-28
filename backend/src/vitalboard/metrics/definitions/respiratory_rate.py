from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="respiratory_rate",
    name="Atemfrequenz",
    category=Category.VITALS,
    unit="/min",
    aggregation=Aggregation.AVERAGE,
    decimals=1,
    valid=(4, 70),
    apple="RespiratoryRate",
    hae="respiratory_rate",
    loinc="9279-1",
    ucum="/min",
    explanation=Explanation(
        what="Atemzüge pro Minute, meist im Schlaf gemessen.",
        how="Die Uhr leitet sie aus kleinen Bewegungen ab.",
    ),
)
