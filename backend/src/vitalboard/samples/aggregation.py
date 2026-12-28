"""Rechnet Einzelwerte zu Stunden und Tagen zusammen. Reine Funktionen ohne Datenbank.

Das Kernproblem: Uhr, Handy und Sync-Apps melden dieselbe Bewegung mehrfach.
"""

from bisect import bisect_left
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from enum import IntEnum, StrEnum
from statistics import fmean
from zoneinfo import ZoneInfo


class SourceKind(StrEnum):
    MANUAL = "manual"
    # Stundensumme, vom Handy schon um Doppelte bereinigt.
    MERGED_HOUR = "merged_hour"
    # Tagessumme, vom Handy schon um Doppelte bereinigt.
    MERGED_DAY = "merged_day"
    WATCH = "watch"
    PHONE = "phone"
    OTHER = "other"


# Kleinere Zahl gewinnt, wenn zwei Quellen dieselbe Zeit abdecken.
PRIORITY = {
    SourceKind.MERGED_HOUR: 0,
    SourceKind.WATCH: 1,
    SourceKind.PHONE: 2,
    SourceKind.OTHER: 3,
}


@dataclass(frozen=True, slots=True)
class Sample:
    start: datetime
    end: datetime
    value: float
    source_id: int
    kind: SourceKind = SourceKind.OTHER
    low: float | None = None
    high: float | None = None


@dataclass(frozen=True, slots=True)
class DayValue:
    value: float
    low: float
    high: float
    count: int
    extra: dict[str, float | str] = field(default_factory=dict)


class Coverage:
    """Menge abgedeckter Zeit als sortierte Intervalle ohne Überlappung."""

    def __init__(self) -> None:
        self._starts: list[datetime] = []
        self._ends: list[datetime] = []

    def free_parts(self, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
        parts = []
        i = bisect_left(self._ends, start)
        while start < end and i < len(self._starts) and self._starts[i] < end:
            if self._starts[i] > start:
                parts.append((start, self._starts[i]))
            start = max(start, self._ends[i])
            i += 1
        if start < end:
            parts.append((start, end))
        return parts

    def contains(self, moment: datetime) -> bool:
        i = bisect_left(self._ends, moment)
        return i < len(self._starts) and self._starts[i] < moment < self._ends[i]

    def add(self, start: datetime, end: datetime) -> None:
        if start >= end:
            return
        i = bisect_left(self._ends, start)
        j = i
        while j < len(self._starts) and self._starts[j] <= end:
            start = min(start, self._starts[j])
            end = max(end, self._ends[j])
            j += 1
        self._starts[i:j] = [start]
        self._ends[i:j] = [end]


def merge_day(samples: Iterable[Sample]) -> list[tuple[datetime, datetime, float]]:
    """Summierbare Werte eines Tages ohne Doppelzählung.

    1. Handeinträge zählen immer zusätzlich.
    2. Tagessummen zählen nur, wenn es keine Stundensummen gibt. Dann ersetzen sie
       alle Einzelwerte. Bei mehreren Tagessummen gilt die größte.
    3. Sonst gewinnt je Zeitabschnitt die Quelle mit der höheren Priorität. Ein nur
       teilweise verdeckter Wert zählt anteilig.
    """
    manual: list[Sample] = []
    day_totals: list[Sample] = []
    by_source: defaultdict[tuple[int, int], list[Sample]] = defaultdict(list)
    for sample in samples:
        if sample.kind is SourceKind.MANUAL:
            manual.append(sample)
        elif sample.kind is SourceKind.MERGED_DAY:
            day_totals.append(sample)
        else:
            by_source[PRIORITY[sample.kind], sample.source_id].append(sample)

    result = [(s.start, s.end, s.value) for s in manual]
    has_hours = any(rank == PRIORITY[SourceKind.MERGED_HOUR] for rank, _ in by_source)
    if day_totals and not has_hours:
        best = max(day_totals, key=lambda s: s.value)
        return [*result, (best.start, best.end, best.value)]

    covered = Coverage()
    for key in sorted(by_source):
        group = by_source[key]
        for s in group:
            length = (s.end - s.start).total_seconds()
            if length <= 0:
                if not covered.contains(s.start):
                    result.append((s.start, s.end, s.value))
                continue
            for start, end in covered.free_parts(s.start, s.end):
                result.append((start, end, s.value * (end - start).total_seconds() / length))
        # Erst danach: Werte derselben Quelle verdrängen sich nicht gegenseitig.
        for s in group:
            covered.add(s.start, s.end)
    return result


def sum_day(samples: Sequence[Sample]) -> DayValue | None:
    if not samples:
        return None
    total = sum(value for _, _, value in merge_day(samples))
    return DayValue(value=total, low=total, high=total, count=len(samples))


def sum_hours(samples: Sequence[Sample], tz: ZoneInfo) -> dict[int, float]:
    """Summe je Ortszeit-Stunde. Reine Tagessummen lassen sich nicht aufteilen: leer."""
    hours: defaultdict[int, float] = defaultdict(float)
    for start, end, value in merge_day(samples):
        length = (end - start).total_seconds()
        if length > 3 * 3600:
            continue
        if length <= 0:
            hours[start.astimezone(tz).hour] += value
            continue
        moment = start.astimezone(UTC)
        stop = end.astimezone(UTC)
        while moment < stop:
            border = moment.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
            part = min(border, stop)
            share = (part - moment).total_seconds() / length
            hours[moment.astimezone(tz).hour] += value * share
            moment = part
    return dict(hours)


def average_day(samples: Sequence[Sample]) -> DayValue | None:
    """Mittel der Stundenmittel.

    Beim Training misst die Uhr alle paar Sekunden, in Ruhe alle paar Minuten. Ein
    einfaches Mittel würde das Training deshalb stark übergewichten.
    """
    if not samples:
        return None
    hours: defaultdict[datetime, list[float]] = defaultdict(list)
    for s in samples:
        hours[s.start.astimezone(UTC).replace(minute=0, second=0, microsecond=0)].append(s.value)
    return DayValue(
        value=fmean(fmean(values) for values in hours.values()),
        low=min(s.value if s.low is None else s.low for s in samples),
        high=max(s.value if s.high is None else s.high for s in samples),
        count=len(samples),
    )


def latest_day(samples: Sequence[Sample]) -> DayValue | None:
    if not samples:
        return None
    values = [s.value for s in samples]
    last = max(samples, key=lambda s: s.start)
    return DayValue(value=last.value, low=min(values), high=max(values), count=len(values))


class Stage(IntEnum):
    """Schlafphasen mit den Zahlen aus HealthKit (HKCategoryValueSleepAnalysis)."""

    IN_BED = 0
    ASLEEP = 1
    AWAKE = 2
    CORE = 3
    DEEP = 4
    REM = 5


DETAILED = {Stage.CORE, Stage.DEEP, Stage.REM}
SLEEPING = DETAILED | {Stage.ASLEEP}


def night_of(start: datetime, tz: ZoneInfo) -> date:
    """Eine Nacht gehört zum Tag des Aufwachens. Sie beginnt um 18 Uhr Ortszeit."""
    return (start.astimezone(tz).replace(tzinfo=None) + timedelta(hours=6)).date()


def night_bounds(day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    return (
        datetime.combine(day - timedelta(days=1), time(18), tz),
        datetime.combine(day, time(18), tz),
    )


def best_sleep_source(samples: Sequence[Sample]) -> list[Sample]:
    """Phasen verschiedener Geräte lassen sich nicht mischen: Genau eine Quelle gilt.

    Eine Quelle mit einzelnen Phasen schlägt eine ohne, danach zählt die längere Dauer.
    """
    groups: defaultdict[int, list[Sample]] = defaultdict(list)
    for s in samples:
        groups[s.source_id].append(s)

    def rank(group: list[Sample]) -> tuple[bool, float]:
        return any(s.value in DETAILED for s in group), _hours(group, SLEEPING)

    return max(groups.values(), key=rank, default=[])


def _hours(samples: Iterable[Sample], stages: Iterable[int]) -> float:
    """Dauer in Stunden. Überlappende Abschnitte zählen einmal."""
    wanted = set(stages)
    covered = Coverage()
    seconds = 0.0
    for s in samples:
        if s.value in wanted:
            seconds += sum((b - a).total_seconds() for a, b in covered.free_parts(s.start, s.end))
            covered.add(s.start, s.end)
    return seconds / 3600


def sleep_night(samples: Sequence[Sample], tz: ZoneInfo) -> DayValue | None:
    """Eine Nacht: Schlafdauer in Stunden, Phasen, Einschlaf- und Aufwachzeit."""
    night = best_sleep_source(samples)
    asleep = sorted((s for s in night if s.value in SLEEPING), key=lambda s: s.start)
    if not asleep:
        return None

    # Hauptschlaf: der längste Block. Pausen über einer Stunde trennen Nickerchen ab.
    blocks: list[tuple[datetime, datetime]] = []
    for s in asleep:
        if blocks and s.start - blocks[-1][1] <= timedelta(hours=1):
            blocks[-1] = (blocks[-1][0], max(blocks[-1][1], s.end))
        else:
            blocks.append((s.start, s.end))
    bed, wake = max(blocks, key=lambda b: b[1] - b[0])

    total = _hours(asleep, SLEEPING)
    extra: dict[str, float | str] = {
        "deep": _hours(night, {Stage.DEEP}),
        "core": _hours(night, {Stage.CORE}),
        "rem": _hours(night, {Stage.REM}),
        "unspecified": _hours(night, {Stage.ASLEEP}),
        "awake": _hours(night, {Stage.AWAKE}),
        "in_bed": _hours(night, {Stage.IN_BED}),
        "asleep_at": bed.astimezone(tz).strftime("%H:%M"),
        "awake_at": wake.astimezone(tz).strftime("%H:%M"),
    }
    return DayValue(value=total, low=total, high=total, count=len(night), extra=extra)
