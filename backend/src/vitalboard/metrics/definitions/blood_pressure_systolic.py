from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric, Range

METRIC = Metric(
    id="blood_pressure_systolic",
    name="Blutdruck systolisch",
    category=Category.HEART,
    unit="mmHg",
    aggregation=Aggregation.AVERAGE,
    valid=(50, 280),
    apple="BloodPressureSystolic",
    hae="blood_pressure_systolic",
    loinc="8480-6",
    ucum="mm[Hg]",
    manual=True,
    higher_is_better=False,
    explanation=Explanation(
        what="Der Druck in den Arterien, wenn das Herz pumpt.",
        how="Miss sitzend nach fünf Minuten Ruhe und immer am selben Arm.",
        ranges=(
            Range("Nicht erhöht", None, 120),
            Range("Erhöht", 120, 140),
            Range("Hoch", 140, None),
        ),
        source_name="ESC 2024",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Elevated-Blood-Pressure-and-Hypertension",
    ),
)
