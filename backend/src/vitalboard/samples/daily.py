"""Berechnet daily aus samples neu."""

from collections.abc import Callable, Sequence
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.metrics.base import Aggregation
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.aggregation import (
    DayValue,
    Sample,
    SourceKind,
    average_day,
    latest_day,
    night_bounds,
    night_of,
    sleep_night,
    sum_day,
)
from vitalboard.samples.models import DailyRecord, SampleRecord, Source


def day_function(
    aggregation: Aggregation, tz: ZoneInfo
) -> Callable[[Sequence[Sample]], DayValue | None]:
    return {
        Aggregation.SUM: sum_day,
        Aggregation.AVERAGE: average_day,
        Aggregation.LATEST: latest_day,
        Aggregation.SLEEP: lambda samples: sleep_night(samples, tz),
    }[aggregation]


def day_of(aggregation: Aggregation, moment: datetime, tz: ZoneInfo) -> date:
    if aggregation is Aggregation.SLEEP:
        return night_of(moment, tz)
    return moment.astimezone(tz).date()


def day_bounds(aggregation: Aggregation, day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    if aggregation is Aggregation.SLEEP:
        return night_bounds(day, tz)
    return (
        datetime.combine(day, time(), tz),
        datetime.combine(day + timedelta(days=1), time(), tz),
    )


async def rebuild_daily(
    db: AsyncSession,
    user_id: int,
    metric: str,
    first: datetime,
    last: datetime,
    tz: ZoneInfo,
) -> None:
    aggregation = all_metrics()[metric].aggregation
    # Ringe haben keine Rohwerte und dürfen nicht gelöscht werden.
    if aggregation is Aggregation.RINGS:
        return
    first_day, last_day = day_of(aggregation, first, tz), day_of(aggregation, last, tz)
    start = day_bounds(aggregation, first_day, tz)[0]
    end = day_bounds(aggregation, last_day, tz)[1]
    compute = day_function(aggregation, tz)

    rows: list[dict[str, object]] = []

    def finish(day: date, samples: list[Sample]) -> None:
        if value := compute(samples):
            rows.append(
                {
                    "user_id": user_id,
                    "metric": metric,
                    "day": day,
                    "value": value.value,
                    "low": value.low,
                    "high": value.high,
                    "count": value.count,
                    "extra": value.extra,
                }
            )

    query = (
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
        .execution_options(yield_per=5000)
    )
    # Gestreamt: Es liegt immer nur ein Tag im Speicher.
    current: date | None = None
    samples: list[Sample] = []
    stream = await db.stream(query)
    # In Blöcken: Jeder einzelne await je Zeile wäre teurer als die Rechnung selbst.
    async for partition in stream.partitions():
        for start_at, end_at, value, source_id, kind, low, high in partition:
            day = day_of(aggregation, start_at, tz)
            if day != current:
                if current is not None:
                    finish(current, samples)
                current, samples = day, []
            samples.append(Sample(start_at, end_at, value, source_id, SourceKind(kind), low, high))
    if current is not None:
        finish(current, samples)

    await db.execute(
        delete(DailyRecord).where(
            DailyRecord.user_id == user_id,
            DailyRecord.metric == metric,
            DailyRecord.day.between(first_day, last_day),
        )
    )
    if rows:
        await db.execute(insert(DailyRecord), rows)


async def rebuild_all(db: AsyncSession, tz: ZoneInfo) -> int:
    """Alles neu berechnen, etwa nach einem Wechsel der Zeitzone."""
    found = await db.execute(
        select(
            SampleRecord.user_id,
            SampleRecord.metric,
            func.min(SampleRecord.start_at),
            func.max(SampleRecord.start_at),
        ).group_by(SampleRecord.user_id, SampleRecord.metric)
    )
    ranges = found.all()
    known = all_metrics()
    for user_id, metric, first, last in ranges:
        if metric in known:
            # Ein anderer Tagesschnitt lässt sonst alte Randtage stehen.
            await db.execute(
                delete(DailyRecord).where(
                    DailyRecord.user_id == user_id, DailyRecord.metric == metric
                )
            )
            await rebuild_daily(db, user_id, metric, first, last, tz)
    return len(ranges)
