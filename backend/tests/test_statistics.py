import random
from datetime import date, timedelta

from vitalboard.insights import service, texts
from vitalboard.insights.statistics import (
    Correlation,
    Direction,
    Trend,
    correlation,
    percentile,
    usual_range,
    weekly_trend,
)
from vitalboard.metrics.registry import all_metrics

END = date(2026, 6, 30)
DAYS = [END - timedelta(days=i) for i in range(84)]
METRICS = all_metrics()


def test_trend() -> None:
    rising = weekly_trend({d: 100.0 - i * 0.5 for i, d in enumerate(DAYS)}, END)
    assert rising is not None and rising.direction is Direction.RISING and rising.change > 20
    flat = weekly_trend(dict.fromkeys(DAYS, 5.0), END)
    assert flat is not None and flat.direction is Direction.STABLE
    assert weekly_trend(dict.fromkeys(DAYS[:30], 1.0), END) is None


def test_trend_ignores_noise_and_outliers() -> None:
    rng = random.Random(1)
    wrong = sum(
        trend is not None and trend.direction is not Direction.STABLE
        for trend in (weekly_trend({d: rng.gauss(100, 30) for d in DAYS}, END) for _ in range(500))
    )
    assert wrong <= 15
    spike = dict.fromkeys(DAYS, 50.0) | {DAYS[0]: 5000.0}
    found = weekly_trend(spike, END)
    assert found is not None and found.direction is Direction.STABLE


def test_usual_range_and_percentile() -> None:
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert usual_range([float(i) for i in range(101)]) == (10.0, 90.0)
    assert usual_range([1.0] * 27) is None


def test_correlation_with_lag() -> None:
    rng = random.Random(2)
    first = {d: rng.random() for d in DAYS}
    second = {d + timedelta(days=1): v + rng.gauss(0, 0.2) for d, v in first.items()}
    lagged, same = correlation(first, second, 1), correlation(first, second, 0)
    assert lagged is not None and lagged.rho > 0.6
    assert same is not None and abs(same.rho) < 0.3
    assert correlation(first, dict.fromkeys(DAYS, 1.0)) is None
    assert correlation({d: 1.0 for d in DAYS[:44]}, first) is None


def test_today_does_not_count_for_sums() -> None:
    days = dict.fromkeys(DAYS, 8000.0) | {END: 100.0}
    steps = service.analyze(METRICS["steps"], days, END)
    assert (steps.unusual, steps.averages["7"]) == (None, 8000)
    pulse = service.analyze(METRICS["resting_heart_rate"], days, END)
    assert pulse.unusual == "low"


def test_too_little_data_says_nothing() -> None:
    found = service.analyze(METRICS["body_mass"], {END: 80.0}, END)
    assert (found.usual, found.trend, found.unusual, found.highest) == (None, None, None, None)
    assert found.averages == {"7": None, "28": None, "90": None}
    assert (found.weekdays, found.texts) == ([], [])


def test_old_values_are_not_news() -> None:
    days = {END - timedelta(days=i): 80.0 for i in range(20, 60)}
    days[END - timedelta(days=19)] = 95.0
    assert service.analyze(METRICS["body_mass"], days, END).unusual is None


def test_bedtime_around_midnight() -> None:
    assert service.bedtime_spread(["23:50", "00:10"] * 7) == 10
    assert service.bedtime_spread(["23:00"] * 13) is None


def test_sentences() -> None:
    steps, sleep, mass = METRICS["steps"], METRICS["sleep"], METRICS["body_mass"]
    assert texts.number(8123, 0) == "8.123"
    assert texts.number(81.0, 1) == "81"
    assert texts.number(81.4, 1) == "81,4"
    assert texts.quantity(7.4, sleep) == "7 Std. 24 Min."
    assert texts.quantity(7000, steps) == "7.000"
    rising = Trend(Direction.RISING, 1.5, 2.0, 12)
    assert texts.trend_text(mass, rising) == (
        "Gewicht: seit 12 Wochen steigend, insgesamt um 1,5 kg (2 %)."
    )
    stable = Trend(Direction.STABLE, 0, 0, 12)
    assert texts.trend_text(mass, stable) == "Gewicht: seit 12 Wochen stabil."
    assert "weniger" in texts.unusual_text(steps, 100, 5000, 9000)
    pair = ("caffeine", "sleep", 1)
    assert texts.correlation_text(pair, Correlation(-0.6, 0.001, 90)) == (
        "Nach Tagen mit mehr Koffein schläfst du deutlich kürzer. "
        "Das zeigt einen Zusammenhang, keine Ursache."
    )
    for first, second, _ in texts.PAIRS:
        assert first in METRICS and second in METRICS


def test_rounding_and_the_limit_of_unusual_values() -> None:
    # 87,6 liegt unter 87,8, angezeigt wird aber beides als 88.
    pulse = {d: 87.8 + i % 10 for i, d in enumerate(DAYS)} | {END: 87.6}
    assert service.analyze(METRICS["walking_heart_rate"], pulse, END).unusual is None

    def outlier(value: float) -> service.Analysis:
        days = {d: 50.0 + i % 10 for i, d in enumerate(DAYS)} | {END: value}
        return service.analyze(METRICS["resting_heart_rate"], days, END)

    found = service.highlights({str(v): outlier(v) for v in (65, 90, 70, 80, 75)})
    assert [h.metric for h in found if h.kind == "unusual"] == ["90", "80", "75"]
