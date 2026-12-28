from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric, Range

METRIC = Metric(
    id="caffeine",
    name="Koffein",
    category=Category.NUTRITION,
    unit="mg",
    aggregation=Aggregation.SUM,
    valid=(0, 5000),
    apple="DietaryCaffeine",
    hae="dietary_caffeine",
    manual=True,
    higher_is_better=False,
    explanation=Explanation(
        what="Aufgenommenes Koffein.",
        how="Zählt nur, was du oder eine App einträgt.",
        ranges=(Range("Unbedenklich für gesunde Erwachsene", None, 400),),
        source_name="EFSA",
        source_url="https://www.efsa.europa.eu/en/topics/topic/caffeine",
    ),
)
