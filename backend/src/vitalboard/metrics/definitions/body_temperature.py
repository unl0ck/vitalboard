from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="body_temperature",
    name="Körpertemperatur",
    category=Category.VITALS,
    unit="°C",
    aggregation=Aggregation.AVERAGE,
    decimals=1,
    valid=(30, 45),
    apple="BodyTemperature",
    hae="body_temperature",
    loinc="8310-5",
    ucum="Cel",
    manual=True,
    explanation=Explanation(
        what="Deine Körpertemperatur.",
        how="Der Messort macht einen Unterschied von bis zu einem Grad.",
    ),
)
