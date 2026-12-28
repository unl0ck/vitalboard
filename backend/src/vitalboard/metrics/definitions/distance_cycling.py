from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="distance_cycling",
    name="Radfahren",
    category=Category.ACTIVITY,
    unit="km",
    aggregation=Aggregation.SUM,
    decimals=2,
    valid=(0, 1000),
    apple="DistanceCycling",
    hae="distance_cycling",
    higher_is_better=True,
    explanation=Explanation(
        what="Die Strecke, die du mit dem Rad gefahren bist.",
        how="Gemessen per GPS oder von einem Radsensor während eines Trainings.",
    ),
)
