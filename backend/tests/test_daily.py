from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.db import TZ, add_user, local, run_db
from vitalboard.samples.aggregation import SourceKind, Stage
from vitalboard.samples.daily import rebuild_all, rebuild_daily
from vitalboard.samples.models import DailyRecord, SampleRecord
from vitalboard.samples.writer import SampleRow, write_samples


def row(metric: str, start: str, minutes: int, value: float, source: str = "Uhr") -> SampleRow:
    kind = SourceKind.PHONE if source == "Handy" else SourceKind.WATCH
    begin = local(start)
    return SampleRow(metric, begin, begin + timedelta(minutes=minutes), value, source, kind)


async def store(db: AsyncSession, user: int, rows: list[SampleRow]) -> None:
    result = await write_samples(db, user, rows)
    for metric, (first, last) in result.ranges.items():
        await rebuild_daily(db, user, metric, first, last, TZ)


async def days(db: AsyncSession, metric: str) -> dict[date, float]:
    found = await db.execute(
        select(DailyRecord.day, DailyRecord.value).where(DailyRecord.metric == metric)
    )
    return {day: value for day, value in found}


def test_sum_without_double_counting_and_local_days() -> None:
    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        await store(
            db,
            user,
            [
                row("steps", "2026-01-05T08:00", 60, 1000),
                row("steps", "2026-01-05T08:00", 60, 900, "Handy"),
                row("steps", "2026-01-05T23:30", 10, 50),
                row("steps", "2026-01-06T00:10", 10, 7),
            ],
        )
        assert await days(db, "steps") == {date(2026, 1, 5): 1050, date(2026, 1, 6): 7}

    run_db(work)


def test_sleep_counts_for_the_day_of_waking() -> None:
    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        await store(
            db,
            user,
            [
                row("sleep", "2026-01-05T23:00", 120, Stage.CORE),
                row("sleep", "2026-01-06T01:00", 60, Stage.DEEP),
            ],
        )
        assert await days(db, "sleep") == {date(2026, 1, 6): 3}
        extra = await db.scalar(select(DailyRecord.extra))
        assert extra is not None
        assert (extra["asleep_at"], extra["deep"]) == ("23:00", 1)

    run_db(work)


def test_rebuild_removes_and_keeps() -> None:
    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        await store(
            db,
            user,
            [
                row("steps", "2026-01-05T08:00", 10, 1),
                row("steps", "2026-01-06T08:00", 10, 2),
            ],
        )
        db.add(
            DailyRecord(
                user_id=user,
                metric="activity_rings",
                day=date(2026, 1, 5),
                value=500,
                low=500,
                high=500,
                count=1,
                extra={},
            )
        )
        await db.execute(delete(SampleRecord).where(SampleRecord.value == 1))
        moment = local("2026-01-05T08:00")
        await rebuild_daily(db, user, "steps", moment, moment, TZ)
        await rebuild_daily(db, user, "activity_rings", moment, moment, TZ)
        assert await days(db, "steps") == {date(2026, 1, 6): 2}
        assert await days(db, "activity_rings") == {date(2026, 1, 5): 500}

    run_db(work)


def test_day_of_clock_change() -> None:
    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        await store(
            db,
            user,
            [
                row("steps", "2026-03-29T00:30", 10, 1),
                row("steps", "2026-03-29T23:30", 10, 2),
            ],
        )
        assert await days(db, "steps") == {date(2026, 3, 29): 3}
        assert datetime(2026, 3, 29, 12, tzinfo=TZ).utcoffset() == timedelta(hours=2)

    run_db(work)


def test_rebuild_all_follows_the_time_zone() -> None:
    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        await store(db, user, [row("steps", "2026-01-06T00:30", 10, 5)])
        assert await rebuild_all(db, ZoneInfo("America/New_York")) == 1
        assert await days(db, "steps") == {date(2026, 1, 5): 5}

    run_db(work)
