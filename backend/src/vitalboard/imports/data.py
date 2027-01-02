"""Eigene Daten mitnehmen oder löschen."""

import csv
import io
from collections.abc import AsyncIterator
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select

from vitalboard.accounts import service
from vitalboard.accounts.deps import Config, CurrentUser
from vitalboard.accounts.schemas import PasswordConfirm
from vitalboard.db import Db, get_sessionmaker
from vitalboard.fhir import export as fhir
from vitalboard.imports.models import Import
from vitalboard.imports.parsers.csv import protect
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.models import DailyRecord, SampleRecord, Source
from vitalboard.workouts.models import Workout

router = APIRouter(tags=["data"])


async def _csv_lines(user_id: int) -> AsyncIterator[str]:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["metric", "start", "end", "value", "unit", "source", "kind"])
    metrics = all_metrics()
    query = (
        select(
            SampleRecord.metric,
            SampleRecord.start_at,
            SampleRecord.end_at,
            SampleRecord.value,
            Source.name,
            Source.kind,
        )
        .join(Source, Source.id == SampleRecord.source_id)
        .where(SampleRecord.user_id == user_id)
        .order_by(SampleRecord.metric, SampleRecord.start_at)
        .execution_options(yield_per=5000)
    )
    # Eigene Sitzung: Die der Anfrage ist beim Streamen schon geschlossen.
    async with get_sessionmaker()() as db:
        async for partition in (await db.stream(query)).partitions():
            for metric, start, end, value, source, kind in partition:
                if metric not in metrics:
                    continue
                writer.writerow(
                    [
                        metric,
                        start.isoformat(),
                        end.isoformat(),
                        value,
                        metrics[metric].unit,
                        protect(source),
                        kind,
                    ]
                )
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate()
    if rest := buffer.getvalue():
        yield rest


@router.get("/export/csv", response_class=StreamingResponse)
async def export_csv(user: CurrentUser) -> StreamingResponse:
    return StreamingResponse(
        _csv_lines(user.id),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="vitalboard.csv"'},
    )


@router.get("/export/fhir", response_class=StreamingResponse)
async def export_fhir(
    user: CurrentUser,
    settings: Config,
    first: Annotated[date | None, Query(alias="from")] = None,
    last: Annotated[date | None, Query(alias="to")] = None,
) -> StreamingResponse:
    return StreamingResponse(
        fhir.bundle(user.id, user.display_name, settings.tz, first, last),
        media_type="application/fhir+json",
        headers={"Content-Disposition": 'attachment; filename="vitalboard-fhir.json"'},
    )


@router.post("/me/health-data/delete", status_code=204)
async def delete_health_data(data: PasswordConfirm, user: CurrentUser, db: Db) -> None:
    await service.confirm_password(user, data.password)
    if await db.scalar(
        select(Import.id).where(Import.user_id == user.id, Import.status.in_(("queued", "running")))
    ):
        raise HTTPException(409, "Bitte warte, bis der laufende Import fertig ist")
    for model in (Workout, SampleRecord, DailyRecord, Source, Import):
        await db.execute(delete(model).where(model.user_id == user.id))
