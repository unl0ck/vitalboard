"""Lesende Abfragen auf Messwerte."""

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from itertools import groupby
from statistics import fmean
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.metrics.base import Aggregation, Metric
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.aggregation import (
    Sample,
    SourceKind,
    best_sleep_source,
    night_bounds,
    sum_hours,
)
from vitalboard.samples.daily import day_bounds
from vitalboard.samples.models import DailyRecord, SampleRecord, Source
from vitalboard.samples.schemas import DayOut, DayPoint, OverviewMetric, Segment
from vitalboard.samples.series import Day, Point

RECENT_DAYS = 28
CHART_DAYS = 14


def _average(
    rows: Sequence[DailyRecord], today: date, days: int, aggregation: Aggregation
) -> float | None:
    values = [
        row.value
        for row in rows
        if today - timedelta(days=days) < row.day <= today
        # Der laufende Tag ist bei Summen noch nicht vollständig.
        and not (aggregation is Aggregation.SUM and row.day == today)
    ]
    return fmean(values) if values else None


async def overview(db: AsyncSession, user_id: int, today: date) -> list[OverviewMetric]:
    """Genau zwei Abfragen, egal wie viele Messgrößen es gibt."""
    known = all_metrics()
    latest = await db.scalars(
        select(DailyRecord)
        .where(DailyRecord.user_id == user_id, DailyRecord.day <= today)
        .distinct(DailyRecord.metric)
        .order_by(DailyRecord.metric, DailyRecord.day.desc())
    )
    newest = {row.metric: row for row in latest if row.metric in known}
    recent = await db.scalars(
        select(DailyRecord)
        .where(
            DailyRecord.user_id == user_id,
            DailyRecord.day > today - timedelta(days=RECENT_DAYS),
            DailyRecord.day <= today,
        )
        .order_by(DailyRecord.metric, DailyRecord.day)
    )
    history = {metric: list(rows) for metric, rows in groupby(recent, lambda r: r.metric)}
    return [
        OverviewMetric(
            id=metric,
            latest=DayOut.model_validate(row),
            days=[
                DayPoint(day=r.day, value=r.value)
                for r in history.get(metric, [])
                if r.day > today - timedelta(days=CHART_DAYS)
            ],
            average_7=_average(history.get(metric, []), today, 7, known[metric].aggregation),
            average_28=_average(
                history.get(metric, []), today, RECENT_DAYS, known[metric].aggregation
            ),
        )
        for metric, row in newest.items()
    ]


async def load_days(
    db: AsyncSession, user_id: int, metric: str, first: date, last: date
) -> list[Day]:
    rows = await db.scalars(
        select(DailyRecord)
        .where(
            DailyRecord.user_id == user_id,
            DailyRecord.metric == metric,
            DailyRecord.day.between(first, last),
        )
        .order_by(DailyRecord.day)
    )
    return [Day(r.day, r.value, r.low, r.high, r.extra) for r in rows]


async def _load_samples(
    db: AsyncSession, user_id: int, metric: str, start: datetime, end: datetime
) -> list[Sample]:
    rows = await db.execute(
        select(
            SampleRecord.start_at,
            SampleRecord.end_at,
            SampleRecord.value,
            SampleRecord.source_id,
            Source.kind,
            SampleRecord.low,
            SampleRecord.high,
        )
        .join(Source, Source.id == SampleRecord.source_id)
        .where(
            SampleRecord.user_id == user_id,
            SampleRecord.metric == metric,
            SampleRecord.start_at >= start,
            SampleRecord.start_at < end,
        )
        .order_by(SampleRecord.start_at)
    )
    return [Sample(a, b, v, s, SourceKind(k), lo, hi) for a, b, v, s, k, lo, hi in rows]


async def hour_points(
    db: AsyncSession, user_id: int, metric: Metric, day: date, tz: ZoneInfo
) -> list[Point]:
    start, end = day_bounds(metric.aggregation, day, tz)
    samples = await _load_samples(db, user_id, metric.id, start, end)
    hours: dict[int, tuple[float, float, float]] = {}
    if metric.aggregation is Aggregation.SUM:
        hours = {hour: (v, v, v) for hour, v in sum_hours(samples, tz).items()}
    elif metric.aggregation in (Aggregation.AVERAGE, Aggregation.LATEST):
        for hour, group in groupby(samples, lambda s: s.start.astimezone(tz).hour):
            values = list(group)
            hours[hour] = (
                fmean(s.value for s in values),
                min(s.value if s.low is None else s.low for s in values),
                max(s.value if s.high is None else s.high for s in values),
            )
    return [
        Point(f"{day.isoformat()}T{hour:02d}:00", value, low, high, 1, {})
        for hour, (value, low, high) in sorted(hours.items())
    ]


async def sleep_segments(db: AsyncSession, user_id: int, day: date, tz: ZoneInfo) -> list[Segment]:
    start, end = night_bounds(day, tz)
    night = best_sleep_source(await _load_samples(db, user_id, "sleep", start, end))

    def local(moment: datetime) -> str:
        return moment.astimezone(tz).strftime("%Y-%m-%dT%H:%M")

    return [Segment(start=local(s.start), end=local(s.end), stage=int(s.value)) for s in night]
