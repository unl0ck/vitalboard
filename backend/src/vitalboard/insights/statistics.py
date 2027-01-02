"""Statistik auf Tageswerten. Reine Funktionen ohne Datenbank."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from itertools import combinations
from math import erfc, sqrt
from statistics import fmean, median


class Direction(StrEnum):
    RISING = "rising"
    FALLING = "falling"
    STABLE = "stable"


@dataclass(frozen=True, slots=True)
class Trend:
    direction: Direction
    # Veränderung über den ganzen Zeitraum in der Einheit der Messgröße.
    change: float
    change_percent: float | None
    weeks: int


def percentile(values: Sequence[float], share: float) -> float:
    """Perzentil mit linearer Interpolation, share zwischen 0 und 1."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * share
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def usual_range(values: Sequence[float]) -> tuple[float, float] | None:
    if len(values) < 28:
        return None
    return percentile(values, 0.1), percentile(values, 0.9)


def _two_sided_p(z: float) -> float:
    return erfc(abs(z) / sqrt(2))


def weekly_trend(days: Mapping[date, float], end: date, weeks: int = 12) -> Trend | None:
    """Trend der Wochenmittel: Steigung nach Theil-Sen, Prüfung nach Mann-Kendall.

    Beide Verfahren sind unempfindlich gegen Ausreißer. Ein Trend gilt nur, wenn er
    statistisch auffällt (p < 0,01) und mindestens 3 % des üblichen Werts ausmacht.
    Die strenge Grenze hält falsche Treffer bei vielen Messgrößen selten.
    """
    groups: defaultdict[int, list[float]] = defaultdict(list)
    for day, value in days.items():
        age = (end - day).days
        if 0 <= age < weeks * 7:
            groups[weeks - 1 - age // 7].append(value)
    points = [(week, fmean(v)) for week, v in sorted(groups.items()) if len(v) >= 3]
    n = len(points)
    if n < 8:
        return None

    pairs = list(combinations(points, 2))
    slope = median((b - a) / (j - i) for (i, a), (j, b) in pairs)
    score = sum((b > a) - (b < a) for (_, a), (_, b) in pairs)
    z = (score - (score > 0) + (score < 0)) / sqrt(n * (n - 1) * (2 * n + 5) / 18)

    change = slope * (points[-1][0] - points[0][0])
    middle = median(value for _, value in points)
    percent = change / abs(middle) * 100 if middle else None
    relevant = percent is None or abs(percent) >= 3
    if change == 0 or not relevant or _two_sided_p(z) >= 0.01:
        direction = Direction.STABLE
    else:
        direction = Direction.RISING if change > 0 else Direction.FALLING
    return Trend(direction, change, percent, n)


def _ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


@dataclass(frozen=True, slots=True)
class Correlation:
    rho: float
    p: float
    days: int


def correlation(
    first: Mapping[date, float], second: Mapping[date, float], lag_days: int = 0
) -> Correlation | None:
    """Rangkorrelation nach Spearman.

    lag_days=1 vergleicht first an einem Tag mit second am Folgetag, zum Beispiel
    Training heute mit Ruhepuls morgen.
    """
    shift = timedelta(days=lag_days)
    pairs = [(v, second[d + shift]) for d, v in first.items() if d + shift in second]
    n = len(pairs)
    if n < 45:
        return None
    a = _ranks([x for x, _ in pairs])
    b = _ranks([y for _, y in pairs])
    mean = (n + 1) / 2
    spread = sqrt(sum((x - mean) ** 2 for x in a) * sum((y - mean) ** 2 for y in b))
    if spread == 0:
        return None
    rho = sum((x - mean) * (y - mean) for x, y in zip(a, b, strict=True)) / spread
    return Correlation(rho, _two_sided_p(rho * sqrt(n - 1)), n)
