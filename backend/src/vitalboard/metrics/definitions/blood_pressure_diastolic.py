from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric, Range

METRIC = Metric(
    id="blood_pressure_diastolic",
    name="Blutdruck diastolisch",
    category=Category.HEART,
    unit="mmHg",
    aggregation=Aggregation.AVERAGE,
    valid=(30, 180),
    apple="BloodPressureDiastolic",
    hae="blood_pressure_diastolic",
    loinc="8462-4",
    ucum="mm[Hg]",
    manual=True,
    higher_is_better=False,
    explanation=Explanation(
        what="Der Druck in den Arterien, wenn sich das Herz füllt.",
        how="Miss sitzend nach fünf Minuten Ruhe und immer am selben Arm.",
        ranges=(
            Range("Nicht erhöht", None, 70),
            Range("Erhöht", 70, 90),
            Range("Hoch", 90, None),
        ),
        source_name="ESC 2024",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Elevated-Blood-Pressure-and-Hypertension",
    ),
)
