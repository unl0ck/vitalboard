"""Rechnet aus Tageswerten die Einordnung. Ohne Datenbank und ohne HTTP."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean, pstdev

from vitalboard.insights import texts
from vitalboard.insights.statistics import (
    Correlation,
    Direction,
    Trend,
    correlation,
    usual_range,
    weekly_trend,
)
from vitalboard.metrics.base import Aggregation, Metric

AVERAGES = {7: 3, 28: 10, 90: 30}  # Zeitraum -> Mindestzahl an Tagen
WEEKDAY_WEEKS = 12
# Ein „zuletzt ungewöhnlich“ von vor Wochen wäre keine Nachricht mehr.
RECENT_DAYS = 7
CORRELATION_DAYS = 180
MIN_RHO = 0.3
MAX_P = 0.05 / len(texts.PAIRS)
# Sonst verdrängen Ausreißer die Trends: Bei vielen Messgrößen gibt es fast täglich einen.
MAX_UNUSUAL = 3

Days = Mapping[date, float]


def last_complete_day(metric: Metric, today: date) -> date:
    """Bei Summen läuft der heutige Tag noch."""
    return today - timedelta(days=1) if metric.aggregation is Aggregation.SUM else today


def _between(days: Days, end: date, length: int) -> dict[date, float]:
    start = end - timedelta(days=length - 1)
    return {day: value for day, value in days.items() if start <= day <= end}


@dataclass(frozen=True, slots=True)
class Analysis:
    averages: dict[str, float | None]
    usual: tuple[float, float] | None
    unusual: str | None
    latest: float | None
    trend: Trend | None
    weekdays: list[tuple[int, float]]
    highest: tuple[date, float] | None
    lowest: tuple[date, float] | None
    texts: list[str]
    # Wie weit außerhalb, gemessen an der Breite des üblichen Bereichs.
    distance: float = 0


def analyze(metric: Metric, days: Days, today: date) -> Analysis:
    end = last_complete_day(metric, today)
    known = {day: value for day, value in days.items() if day <= end}

    averages = {}
    for length, minimum in AVERAGES.items():
        values = _between(known, end, length).values()
        averages[str(length)] = fmean(values) if len(values) >= minimum else None

    recent = _between(known, end, 90)
    usual = usual_range(list(recent.values()))
    latest_day = max(recent, default=None)
    latest = recent[latest_day] if latest_day else None
    unusual, distance = None, 0.0
    if usual and latest_day and (end - latest_day).days < RECENT_DAYS and latest is not None:
        # Verglichen wird, was angezeigt wird: „88 ist weniger als 88“ versteht niemand.
        shown, low, high = (round(v, metric.decimals) for v in (latest, *usual))
        if shown > high or shown < low:
            unusual = "high" if shown > high else "low"
            outside = shown - high if shown > high else low - shown
            distance = outside / max(high - low, 10**-metric.decimals)

    trend = weekly_trend(known, end)

    by_weekday: dict[int, list[float]] = {}
    for day, value in _between(known, end, WEEKDAY_WEEKS * 7).items():
        by_weekday.setdefault(day.weekday(), []).append(value)
    weekdays = [(w, fmean(v)) for w, v in sorted(by_weekday.items()) if len(v) >= 4]

    highest = lowest = None
    if len(known) >= 28:
        highest = max(known.items(), key=lambda item: item[1])
        lowest = min(known.items(), key=lambda item: item[1])

    sentences = []
    if unusual and usual and latest is not None:
        sentences.append(texts.unusual_text(metric, latest, *usual))
    if trend:
        sentences.append(texts.trend_text(metric, trend))
    return Analysis(
        averages, usual, unusual, latest, trend, weekdays, highest, lowest, sentences, distance
    )


def bedtime_spread(times: Sequence[str]) -> float | None:
    """Streuung der Einschlafzeit in Minuten, aus Texten wie „23:10“."""
    if len(times) < 14:
        return None
    minutes = []
    for text in times:
        hour, minute = int(text[:2]), int(text[3:5])
        # Vor 12 Uhr zählt als „nach Mitternacht“, sonst lägen 23:50 und 0:10 weit auseinander.
        minutes.append((hour + 24 if hour < 12 else hour) * 60 + minute)
    return pstdev(minutes)


def correlations(
    series: Mapping[str, Days], metrics: Mapping[str, Metric], today: date
) -> list[tuple[tuple[str, str, int], Correlation]]:
    found = []
    for pair in texts.PAIRS:
        first, second, lag = pair
        if first not in series or second not in series:
            continue
        values = [
            _between(series[m], last_complete_day(metrics[m], today), CORRELATION_DAYS)
            for m in (first, second)
        ]
        result = correlation(values[0], values[1], lag)
        if result and abs(result.rho) >= MIN_RHO and result.p < MAX_P:
            found.append((pair, result))
    return sorted(found, key=lambda item: -abs(item[1].rho))


@dataclass(frozen=True, slots=True)
class Highlight:
    metric: str
    kind: str
    text: str


def highlights(analyses: Mapping[str, Analysis], limit: int = 6) -> list[Highlight]:
    """Erst Ungewöhnliches, dann Trends nach Größe."""
    unusual = [
        Highlight(name, "unusual", found.texts[0])
        for name, found in sorted(analyses.items(), key=lambda item: -item[1].distance)
        if found.unusual
    ][:MAX_UNUSUAL]
    moving = sorted(
        (
            (name, found)
            for name, found in analyses.items()
            if found.trend and found.trend.direction is not Direction.STABLE
        ),
        key=lambda item: -abs(item[1].trend.change_percent or 0) if item[1].trend else 0,
    )
    trends = [Highlight(name, "trend", found.texts[-1]) for name, found in moving]
    return (unusual + trends)[:limit]
