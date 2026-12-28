from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="exercise_minutes",
    name="Training",
    category=Category.ACTIVITY,
    unit="min",
    aggregation=Aggregation.SUM,
    valid=(0, 1440),
    apple="AppleExerciseTime",
    hae="apple_exercise_time",
    loinc="55411-3",
    ucum="min",
    higher_is_better=True,
    explanation=Explanation(
        what="Minuten, in denen du dich mindestens so anstrengst wie beim zügigen Gehen.",
        how="Die Uhr erkennt sie an Puls und Bewegung. Die WHO empfiehlt mindestens 150 Minuten mäßige Bewegung pro Woche.",
        source_name="WHO",
        source_url="https://www.who.int/news-room/fact-sheets/detail/physical-activity",
    ),
)
