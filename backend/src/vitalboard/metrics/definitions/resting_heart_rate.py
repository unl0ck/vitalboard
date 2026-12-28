from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric, Range

METRIC = Metric(
    id="resting_heart_rate",
    name="Ruhepuls",
    category=Category.HEART,
    unit="bpm",
    aggregation=Aggregation.AVERAGE,
    valid=(20, 200),
    apple="RestingHeartRate",
    hae="resting_heart_rate",
    loinc="40443-4",
    ucum="/min",
    higher_is_better=False,
    explanation=Explanation(
        what="Dein Puls, wenn du wach und entspannt bist.",
        how="Die Uhr schätzt ihn aus ruhigen Momenten des Tages. Ausdauertraining senkt ihn oft; "
        "Stress, wenig Schlaf, Alkohol oder ein Infekt können ihn erhöhen.",
        ranges=(Range("Üblich bei Erwachsenen", 60, 100),),
        source_name="American Heart Association",
        source_url="https://www.heart.org/en/health-topics/high-blood-pressure/"
        "the-facts-about-high-blood-pressure/all-about-heart-rate-pulse",
    ),
)
