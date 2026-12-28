from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.db import add_user, local, run_db
from vitalboard.accounts.models import User
from vitalboard.samples.aggregation import SourceKind
from vitalboard.samples.models import SampleRecord, Source
from vitalboard.samples.writer import SampleRow, source_kind, write_samples


def step(start: str, value: float, *, hours: float = 1, source: str = "Uhr") -> SampleRow:
    begin = local(start)
    return SampleRow(
        "steps", begin, begin + timedelta(hours=hours), value, source, SourceKind.WATCH
    )


async def count(db: AsyncSession, user_id: int) -> int:
    query = select(func.count()).select_from(SampleRecord).where(SampleRecord.user_id == user_id)
    return await db.scalar(query) or 0


def test_writing_twice_adds_nothing() -> None:
    rows = [step("2026-01-05T08:00", 100), step("2026-01-05T09:00", 200)]

    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        first = await write_samples(db, user, [*rows, rows[0]])
        assert first.added == {"steps": 2}
        assert first.ranges["steps"] == (rows[0].start, rows[1].start)
        second = await write_samples(db, user, rows)
        assert (second.added, second.ranges) == ({}, {})
        assert await count(db, user) == 2

    run_db(work)


def test_replace_changes_instead_of_doubling() -> None:
    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        await write_samples(db, user, [step("2026-01-05T08:00", 100)], replace=True)
        new = [step("2026-01-05T08:00", 150), step("2026-01-05T08:00", 160)]
        result = await write_samples(db, user, new, replace=True)
        values = await db.scalars(select(SampleRecord.value))
        assert values.all() == [160]
        assert result.added == {"steps": 1}

    run_db(work)


def test_implausible_rows_are_dropped() -> None:
    future = datetime.now(UTC) + timedelta(days=3)
    rows = [
        step("2026-01-05T08:00", -1),
        step("2026-01-05T09:00", 10_000_000),
        step("2026-01-05T10:00", 5, hours=-1),
        SampleRow("steps", future, future, 5, "Uhr", SourceKind.WATCH),
        SampleRow(
            "gibtsnicht",
            local("2026-01-05T10:00"),
            local("2026-01-05T11:00"),
            5,
            "Uhr",
            SourceKind.WATCH,
        ),
    ]

    async def work(db: AsyncSession) -> None:
        user = await add_user(db, "anna")
        assert (await write_samples(db, user, rows)).added == {}
        assert (await write_samples(db, user, [])).added == {}

    run_db(work)


def test_people_do_not_interfere_and_deleting_removes_everything() -> None:
    rows = [step("2026-01-05T08:00", 100)]

    async def work(db: AsyncSession) -> None:
        anna, ben = await add_user(db, "anna"), await add_user(db, "ben")
        for user in (anna, ben):
            assert (await write_samples(db, user, rows)).added == {"steps": 1}
        await write_samples(db, ben, [step("2026-01-05T08:00", 999)], replace=True)
        assert (
            await db.scalars(select(SampleRecord.value).where(SampleRecord.user_id == anna))
        ).all() == [100]
        await db.delete(await db.get_one(User, anna))
        await db.flush()
        assert await count(db, anna) == 0
        assert (await db.scalars(select(Source.user_id))).all() == [ben]

    run_db(work)


def test_source_kind() -> None:
    assert source_kind("Apple Watch von Anna") is SourceKind.WATCH
    assert source_kind("Annas iPhone") is SourceKind.PHONE
    assert source_kind("Health", "name:Apple Watch, model:Watch") is SourceKind.WATCH
    assert source_kind("Withings") is SourceKind.OTHER
