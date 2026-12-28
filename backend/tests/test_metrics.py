from vitalboard.metrics.registry import all_metrics, by_apple_type, by_hae_name


def test_definitions_are_complete() -> None:
    metrics = all_metrics()
    assert metrics["steps"] is by_apple_type()["StepCount"] is by_hae_name()["step_count"]
    for metric in metrics.values():
        assert metric.explanation.what and metric.explanation.how, metric.id
        assert metric.valid[0] < metric.valid[1], metric.id
        assert (metric.loinc is None) or metric.ucum, f"{metric.id}: LOINC braucht UCUM"
        if metric.explanation.ranges:
            assert metric.explanation.source_url, f"{metric.id}: Bereich ohne Quelle"


def test_foreign_names_are_unique() -> None:
    for field in ("apple", "hae", "loinc"):
        names = [getattr(m, field) for m in all_metrics().values() if getattr(m, field)]
        assert len(names) == len(set(names)), field
