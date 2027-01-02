"""Speichert ein Paket: genau ein Ergebnis je Eintrag."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.samples.daily import rebuild_daily
from vitalboard.samples.models import SampleRecord
from vitalboard.samples.writer import SampleRow, WriteResult, write_samples
from vitalboard.sync.health_connect import mapping
from vitalboard.sync.health_connect.schemas import Batch, DayTotal, HourValue, Record
from vitalboard.workouts.models import Workout
from vitalboard.workouts.writer import OPTIONAL, WorkoutRow, write_workouts

Key = tuple[str, datetime, datetime, float]


@dataclass(slots=True)
class _Work:
    db: AsyncSession
    user_id: int
    tz: ZoneInfo
    results: list[dict[str, Any]] = field(default_factory=list)
    changed: WriteResult = field(default_factory=WriteResult)

    def result(self, kind: str, index: int, status: str, reason: str | None = None) -> None:
        entry: dict[str, Any] = {"kind": kind, "index": index, "status": status}
        if reason:
            entry["reason"] = reason
        self.results.append(entry)

    async def delete_samples(self, *conditions: Any) -> int:
        gone = await self.db.execute(
            delete(SampleRecord)
            .where(SampleRecord.user_id == self.user_id, *conditions)
            .returning(SampleRecord.metric, SampleRecord.start_at)
        )
        rows = gone.all()
        for metric, start in rows:
            self.changed.extend(metric, start, start)
        return len(rows)

    async def write(self, rows: Sequence[SampleRow], *, replace: bool = False) -> None:
        self.changed.merge(await write_samples(self.db, self.user_id, rows, replace=replace))


def _key(metric: str, start: datetime, end: datetime, value: float) -> Key:
    return (metric, start, end, round(value, 4))


async def _records(work: _Work, raw: Sequence[dict[str, Any]]) -> None:
    mapped: list[tuple[int, Record, mapping.Mapped]] = []
    for index, item in enumerate(raw):
        try:
            record = Record.model_validate(item)
            mapped.append((index, record, mapping.map_record(record)))
        except ValidationError:
            known = item.get("type") in mapping.WANTED_TYPES
            if known:
                work.result("record", index, "rejected", "malformed")
            else:
                work.result("record", index, "skipped", "type_not_wanted")
        except mapping.Rejected as error:
            work.result("record", index, "rejected", error.reason)
        except mapping.Skipped as error:
            work.result("record", index, "skipped", error.reason)

    ids = [f"hc:{record.id}" for _, record, _ in mapped]
    existing: defaultdict[str, set[Key]] = defaultdict(set)
    rows = await work.db.execute(
        select(
            SampleRecord.external_id,
            SampleRecord.metric,
            SampleRecord.start_at,
            SampleRecord.end_at,
            SampleRecord.value,
        ).where(SampleRecord.user_id == work.user_id, SampleRecord.external_id.in_(ids))
    )
    for external, metric, start, end, value in rows:
        existing[external or ""].add(_key(metric, start, end, value))

    new: list[SampleRow] = []
    outdated: list[str] = []
    for index, record, result in mapped:
        external = f"hc:{record.id}"
        if result.workout:
            work.result("record", index, await _workout(work, result.workout))
            continue
        wanted = {_key(r.metric, r.start, r.end, r.value) for r in result.samples}
        before = existing.get(external, set())
        # Lange Pulsreihen kommen in Teilen mit derselben id: nur ergänzen.
        if record.type == "HeartRateRecord":
            status = "unchanged" if wanted <= before else "inserted"
        elif wanted == before:
            status = "unchanged"
        else:
            status = "updated" if before else "inserted"
        if status == "updated":
            outdated.append(external)
        if status != "unchanged":
            new.extend(result.samples)
        existing[external] = before | wanted
        work.result("record", index, status)
    if outdated:
        await work.delete_samples(SampleRecord.external_id.in_(outdated))
    await work.write(new)


async def _workout(work: _Work, row: WorkoutRow) -> str:
    found = await work.db.scalar(
        select(Workout).where(
            Workout.user_id == work.user_id, Workout.external_id == row.external_id
        )
    )
    if found:
        same = (found.sport, found.start_at, found.end_at) == (row.sport, row.start, row.end)
        if same and all(getattr(found, n) == getattr(row, n) for n in OPTIONAL):
            return "unchanged"
        await work.db.delete(found)
        await work.db.flush()
    added = await write_workouts(work.db, work.user_id, [row])
    if found:
        return "updated"
    # Dasselbe Training kann schon aus dem Apple-Export da sein.
    return "inserted" if added else "unchanged"


async def _day_total(work: _Work, index: int, total: DayTotal) -> None:
    row = mapping.day_total(total, work.tz)
    prefix = mapping.day_prefix(total)
    stored = (
        await work.db.execute(
            select(SampleRecord.external_id, SampleRecord.value).where(
                SampleRecord.user_id == work.user_id,
                SampleRecord.metric == row.metric,
                SampleRecord.external_id.startswith(prefix, autoescape=True),
            )
        )
    ).first()
    if stored and total.computedAt and (stored[0] or "") > (row.external_id or ""):
        work.result("aggregate", index, "skipped", "stale")
        return
    # Bei Wasser heißt 0: Für diesen Tag gibt es nichts mehr.
    empty = total.metric == "HYDRATION_VOLUME_TOTAL" and total.value == 0
    if stored and not empty and round(row.value, 4) == stored[1]:
        work.result("aggregate", index, "unchanged")
        return
    if stored:
        await work.delete_samples(
            SampleRecord.metric == row.metric,
            SampleRecord.external_id.startswith(prefix, autoescape=True),
        )
    if empty:
        work.result("aggregate", index, "deleted" if stored else "unchanged")
        return
    before = work.changed.added.get(row.metric, 0)
    await work.write([row])
    if work.changed.added.get(row.metric, 0) == before:
        work.result("aggregate", index, "rejected", "out_of_range")
    else:
        work.result("aggregate", index, "updated" if stored else "inserted")


async def _hour_value(work: _Work, index: int, value: HourValue) -> None:
    row = mapping.hour_value(value)
    raw = await work.db.scalar(
        select(SampleRecord.start_at)
        .where(
            SampleRecord.user_id == work.user_id,
            SampleRecord.metric == row.metric,
            SampleRecord.start_at >= row.start,
            SampleRecord.start_at < row.end,
            SampleRecord.external_id.startswith("hc:"),
        )
        .limit(1)
    )
    if raw:
        work.result("aggregate", index, "skipped", "hour_already_raw")
        return
    before = work.changed.added.get(row.metric, 0)
    await work.write([row], replace=True)
    added = work.changed.added.get(row.metric, 0) > before
    work.result("aggregate", index, "inserted" if added else "unchanged")


async def _aggregates(work: _Work, raw: Sequence[dict[str, Any]]) -> None:
    for index, item in enumerate(raw):
        metric = item.get("metric")
        try:
            if metric in mapping.DAY_TOTALS:
                await _day_total(work, index, DayTotal.model_validate(item))
            elif metric in mapping.HOURLY:
                await _hour_value(work, index, HourValue.model_validate(item))
            else:
                work.result("aggregate", index, "skipped", "type_not_wanted")
        except ValidationError, ValueError:
            work.result("aggregate", index, "rejected", "malformed")
        except mapping.Rejected as error:
            work.result("aggregate", index, "rejected", error.reason)


async def _deletes(work: _Work, ids: Sequence[str]) -> None:
    for index, ident in enumerate(ids):
        external = f"hc:{ident.lower()}"
        samples = await work.delete_samples(SampleRecord.external_id == external)
        workouts = await work.db.execute(
            delete(Workout)
            .where(Workout.user_id == work.user_id, Workout.external_id == external)
            .returning(Workout.id)
        )
        found = samples or workouts.first()
        work.result("delete", index, "deleted" if found else "not_found")


async def apply(db: AsyncSession, user_id: int, batch: Batch, tz: ZoneInfo) -> dict[str, Any]:
    work = _Work(db, user_id, tz)
    await _deletes(work, batch.deletes)
    await _records(work, batch.records)
    await _aggregates(work, batch.aggregates)
    for metric, (first, last) in work.changed.ranges.items():
        await rebuild_daily(db, user_id, metric, first, last, tz)
    order = {"record": 0, "aggregate": 1, "delete": 2}
    results = sorted(work.results, key=lambda r: (order[r["kind"]], r["index"]))
    return {
        "accepted": sum(r["status"] != "rejected" for r in results),
        "results": results,
    }
