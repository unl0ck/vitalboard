from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import delete, func, select

from vitalboard.accounts.deps import Config, CurrentUser
from vitalboard.config import Settings
from vitalboard.db import Db
from vitalboard.imports.models import Import
from vitalboard.metrics.base import Aggregation, Metric
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples import queries
from vitalboard.samples.aggregation import SourceKind
from vitalboard.samples.daily import rebuild_daily
from vitalboard.samples.models import SampleRecord, Source
from vitalboard.samples.schemas import (
    BloodPressureIn,
    EntryIn,
    EntryOut,
    Overview,
    PointOut,
    SeriesOut,
    SummaryOut,
)
from vitalboard.samples.series import TimeRange, bucketize, next_end, summarize, window
from vitalboard.samples.writer import SampleRow, write_samples

router = APIRouter(tags=["samples"])

MANUAL_SOURCE = "Eigener Eintrag"


def _metric(metric_id: str) -> Metric:
    if (metric := all_metrics().get(metric_id)) is None:
        raise HTTPException(404, "Diese Messgröße gibt es nicht")
    return metric


def _today(settings: Settings) -> date:
    return datetime.now(settings.tz).date()


@router.get("/overview")
async def overview(user: CurrentUser, db: Db, settings: Config) -> Overview:
    today = _today(settings)
    last_import = await db.scalar(
        select(func.max(Import.finished_at)).where(
            Import.user_id == user.id, Import.status == "done"
        )
    )
    return Overview(
        today=today,
        metrics=await queries.overview(db, user.id, today),
        last_import_at=last_import,
        last_sync_at=None,
    )


@router.get("/metrics/{metric_id}/series")
async def series(
    metric_id: str,
    user: CurrentUser,
    db: Db,
    settings: Config,
    time_range: Annotated[TimeRange, Query(alias="range")] = TimeRange.WEEK,
    end: Annotated[date | None, Query(ge=date(1900, 1, 1))] = None,
) -> SeriesOut:
    metric = _metric(metric_id)
    today = _today(settings)
    end = end or today
    if end > today:
        raise HTTPException(422, "Das Datum liegt in der Zukunft")
    span = window(time_range, end)
    days = await queries.load_days(db, user.id, metric.id, span.first, span.last)
    previous_end = span.first - timedelta(days=1)

    segments = []
    previous = None
    if time_range is TimeRange.DAY:
        points = await queries.hour_points(db, user.id, metric, end, settings.tz)
        if metric.aggregation is Aggregation.SLEEP:
            segments = await queries.sleep_segments(db, user.id, end, settings.tz)
    else:
        points = bucketize(days, span)
        before = window(time_range, previous_end)
        previous = summarize(
            await queries.load_days(db, user.id, metric.id, before.first, before.last),
            metric.aggregation,
            time_range,
        )
    summary = summarize(days, metric.aggregation, time_range)
    return SeriesOut(
        metric=metric.id,
        range=time_range,
        bucket=span.bucket,
        first=span.first,
        last=span.last,
        points=[PointOut.model_validate(p) for p in points],
        summary=SummaryOut.model_validate(summary) if summary else None,
        previous_value=previous.value if previous else None,
        previous_end=previous_end,
        next_end=next_end(time_range, end, today),
        segments=segments,
    )


@router.get("/metrics/{metric_id}/entries")
async def entries(
    metric_id: str,
    user: CurrentUser,
    db: Db,
    before: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[EntryOut]:
    query = (
        select(SampleRecord, Source)
        .join(Source, Source.id == SampleRecord.source_id)
        .where(SampleRecord.user_id == user.id, SampleRecord.metric == _metric(metric_id).id)
        .order_by(SampleRecord.start_at.desc())
        .limit(limit)
    )
    if before:
        query = query.where(SampleRecord.start_at < before)
    return [
        EntryOut(
            start=sample.start_at,
            end=sample.end_at,
            value=sample.value,
            source=source.name,
            manual=source.kind == SourceKind.MANUAL,
        )
        for sample, source in await db.execute(query)
    ]


async def _add_manual(
    db: Db, user_id: int, settings: Settings, at: datetime, values: list[tuple[str, float]]
) -> None:
    at = at if at.tzinfo else at.replace(tzinfo=settings.tz)
    if at > datetime.now(settings.tz) + timedelta(minutes=5):
        raise HTTPException(422, "Der Zeitpunkt liegt in der Zukunft")
    for metric_id, value in values:
        metric = _metric(metric_id)
        if not metric.manual:
            raise HTTPException(422, f"{metric.name} lässt sich nicht von Hand eintragen")
        if not metric.valid[0] <= value <= metric.valid[1]:
            raise HTTPException(422, f"{metric.name}: Dieser Wert ist nicht plausibel")
    rows = [
        SampleRow(metric_id, at, at, value, MANUAL_SOURCE, SourceKind.MANUAL)
        for metric_id, value in values
    ]
    await write_samples(db, user_id, rows)
    for metric_id, _ in values:
        await rebuild_daily(db, user_id, metric_id, at, at, settings.tz)


@router.post("/metrics/{metric_id}/entries", status_code=204)
async def add_entry(
    metric_id: str, data: EntryIn, user: CurrentUser, db: Db, settings: Config
) -> None:
    await _add_manual(db, user.id, settings, data.at, [(metric_id, data.value)])


@router.post("/blood-pressure", status_code=204)
async def add_blood_pressure(
    data: BloodPressureIn, user: CurrentUser, db: Db, settings: Config
) -> None:
    if data.diastolic >= data.systolic:
        raise HTTPException(422, "Der untere Wert muss kleiner als der obere sein")
    values = [
        ("blood_pressure_systolic", data.systolic),
        ("blood_pressure_diastolic", data.diastolic),
    ]
    await _add_manual(db, user.id, settings, data.at, values)


@router.delete("/metrics/{metric_id}/entries", status_code=204)
async def delete_entry(
    metric_id: str, at: datetime, value: float, user: CurrentUser, db: Db, settings: Config
) -> None:
    metric = _metric(metric_id)
    manual = select(Source.id).where(Source.user_id == user.id, Source.kind == SourceKind.MANUAL)
    gone = await db.execute(
        delete(SampleRecord)
        .where(
            SampleRecord.user_id == user.id,
            SampleRecord.metric == metric.id,
            SampleRecord.start_at == at,
            SampleRecord.value == value,
            SampleRecord.source_id.in_(manual),
        )
        .returning(SampleRecord.start_at)
    )
    if not gone.all():
        raise HTTPException(404, "Diesen eigenen Eintrag gibt es nicht")
    await rebuild_daily(db, user.id, metric.id, at, at, settings.tz)
