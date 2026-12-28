import pytest

from vitalboard.metrics.registry import all_metrics
from vitalboard.metrics.units import FACTORS, convert


def test_every_metric_has_its_unit() -> None:
    for metric in all_metrics().values():
        assert metric.unit in FACTORS, metric.id


def test_every_factor_is_used() -> None:
    for metric in all_metrics().values():
        for unit, factor in FACTORS[metric.unit].items():
            expected = 2.0 if unit == metric.unit else 2.0 * factor
            assert convert(2.0, unit, metric) == pytest.approx(expected), (metric.id, unit)


def test_examples() -> None:
    metrics = all_metrics()
    assert convert(98.6, "degF", metrics["body_temperature"]) == pytest.approx(37.0)
    assert convert(1500, "m", metrics["distance_walking_running"]) == pytest.approx(1.5)
    assert convert(5.0, "mmol/L", metrics["blood_glucose"]) == pytest.approx(90.078)
    assert convert(1, "lb", metrics["body_mass"]) == pytest.approx(0.45359237)
    assert convert(1, "Meter", metrics["body_mass"]) is None
