"""Zeiträume und Zusammenfassungen für die Diagramme. Ohne Datenbank."""

from calendar import monthrange
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from statistics import fmean
from typing import Any

from vitalboard.metrics.base import Aggregation


class TimeRange(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    HALF_YEAR = "half_year"
    YEAR = "year"


class BucketKind(StrEnum):
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


@dataclass(frozen=True, slots=True)
class Window:
    first: date
    last: date
    bucket: BucketKind
    # Erster Tag jedes Abschnitts, aufsteigend.
    starts: tuple[date, ...]

    def start_of(self, day: date) -> date:
        return next(start for start in reversed(self.starts) if start <= day)


def _add_months(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, 1)


def window(time_range: TimeRange, end: date) -> Window:
    if time_range is TimeRange.DAY:
        return Window(end, end, BucketKind.HOUR, (end,))
    if time_range is TimeRange.YEAR:
        starts = tuple(_add_months(end, offset) for offset in range(-11, 1))
        last = date(end.year, end.month, monthrange(end.year, end.month)[1])
        return Window(starts[0], last, BucketKind.MONTH, starts)
    length, step, kind = {
        TimeRange.WEEK: (7, 1, BucketKind.DAY),
        TimeRange.MONTH: (30, 1, BucketKind.DAY),
        TimeRange.HALF_YEAR: (182, 7, BucketKind.WEEK),
    }[time_range]
    first = end - timedelta(days=length - 1)
    starts = tuple(first + timedelta(days=offset) for offset in range(0, length, step))
    return Window(first, end, kind, starts)


def next_end(time_range: TimeRange, end: date, today: date) -> date | None:
    """Ende des folgenden Zeitraums, None wenn es keinen mehr gibt."""
    current = window(time_range, end)
    if current.last >= today:
        return None
    if time_range is TimeRange.YEAR:
        later = _add_months(end, 12)
        later = later.replace(day=monthrange(later.year, later.month)[1])
    else:
        later = end + timedelta(days=(current.last - current.first).days + 1)
    return min(later, today)


@dataclass(frozen=True, slots=True)
class Day:
    day: date
    value: float
    low: float
    high: float
    extra: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Point:
    at: str
    value: float
    low: float
    high: float
    days: int
    extra: dict[str, Any]


def bucketize(days: Sequence[Day], span: Window) -> list[Point]:
    """Abschnitte ohne Daten fehlen, damit im Diagramm eine Lücke bleibt."""
    groups: defaultdict[date, list[Day]] = defaultdict(list)
    for day in days:
        groups[span.start_of(day.day)].append(day)
    points = []
    for start, group in sorted(groups.items()):
        if span.bucket is BucketKind.DAY:
            extra = group[0].extra
        else:
            numbers: defaultdict[str, list[float]] = defaultdict(list)
            for day in group:
                for key, value in day.extra.items():
                    if isinstance(value, int | float):
                        numbers[key].append(value)
            extra = {key: fmean(values) for key, values in numbers.items()}
        points.append(
            Point(
                at=start.isoformat(),
                value=fmean(d.value for d in group),
                low=min(d.low for d in group),
                high=max(d.high for d in group),
                days=len(group),
                extra=extra,
            )
        )
    return points


@dataclass(frozen=True, slots=True)
class Summary:
    kind: str
    value: float
    low: float
    high: float
    days: int


def summarize(
    days: Sequence[Day], aggregation: Aggregation, time_range: TimeRange
) -> Summary | None:
    if not days:
        return None
    if time_range is TimeRange.DAY and aggregation is Aggregation.SUM:
        kind, value = "total", sum(d.value for d in days)
    elif aggregation is Aggregation.LATEST:
        kind, value = "latest", max(days, key=lambda d: d.day).value
    else:
        kind, value = "average", fmean(d.value for d in days)
    return Summary(kind, value, min(d.low for d in days), max(d.high for d in days), len(days))
