from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="wrist_temperature",
    name="Handgelenktemperatur",
    category=Category.SLEEP,
    unit="°C",
    aggregation=Aggregation.LATEST,
    decimals=2,
    valid=(25, 45),
    apple="AppleSleepingWristTemperature",
    hae="apple_sleeping_wrist_temperature",
    explanation=Explanation(
        what="Die Temperatur am Handgelenk während du schläfst.",
        how="Wichtig ist die Abweichung von deinem üblichen Wert, nicht die Zahl selbst.",
    ),
)
