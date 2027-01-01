"""Dateien hochladen und den Fortschritt abfragen."""

from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid7

import anyio
from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from vitalboard.accounts.deps import Config, CurrentUser
from vitalboard.db import Db
from vitalboard.imports.models import Import
from vitalboard.imports.schemas import ImportOut

router = APIRouter(prefix="/imports", tags=["imports"])

BUSY = "Es läuft schon ein Import. Bitte warte, bis er fertig ist."


async def _receive(request: Request, target: Path, limit: int) -> int:
    """Schreibt den Körper stückweise auf die Platte, nie ganz in den Speicher."""
    size = 0
    async with await anyio.open_file(target, "wb") as file:
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, "Die Datei ist zu groß")
            await file.write(chunk)
    return size


@router.put(
    "",
    status_code=202,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"format": "binary"}}},
        }
    },
)
async def upload(
    request: Request,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
    user: CurrentUser,
    db: Db,
    settings: Config,
) -> ImportOut:
    limit = settings.max_upload_mb * 1024 * 1024
    declared = request.headers.get("content-length", "")
    if not declared.isdigit():
        raise HTTPException(411, "Die Größe der Datei fehlt")
    if int(declared) > limit:
        raise HTTPException(413, "Die Datei ist zu groß")
    # Früh ablehnen, damit niemand umsonst Gigabytes überträgt.
    if await db.scalar(
        select(Import.id).where(Import.user_id == user.id, Import.status.in_(("queued", "running")))
    ):
        raise HTTPException(409, BUSY)

    ident = uuid7()
    folder = anyio.Path(settings.upload_dir)
    await folder.mkdir(parents=True, exist_ok=True)
    part = settings.upload_dir / f"{ident}.part"
    final = settings.upload_dir / str(ident)
    stored = False
    try:
        size = await _receive(request, part, limit)
        if not size:
            raise HTTPException(422, "Die Datei ist leer")
        await anyio.Path(part).rename(final)
        # Der Name dient nur der Anzeige, nie als Pfad.
        job = Import(id=ident, user_id=user.id, filename=filename, size=size)
        db.add(job)
        try:
            await db.flush()
        except IntegrityError as error:
            await db.rollback()
            raise HTTPException(409, BUSY) from error
        await db.refresh(job)
        stored = True
        return ImportOut.model_validate(job)
    finally:
        await anyio.Path(part).unlink(missing_ok=True)
        if not stored:
            await anyio.Path(final).unlink(missing_ok=True)


@router.get("")
async def list_imports(user: CurrentUser, db: Db) -> list[ImportOut]:
    rows = await db.scalars(
        select(Import).where(Import.user_id == user.id).order_by(Import.id.desc()).limit(20)
    )
    return [ImportOut.model_validate(row) for row in rows]


@router.get("/{import_id}")
async def get_import(import_id: UUID, user: CurrentUser, db: Db) -> ImportOut:
    job = await db.scalar(select(Import).where(Import.id == import_id, Import.user_id == user.id))
    if job is None:
        raise HTTPException(404, "Import nicht gefunden")
    return ImportOut.model_validate(job)
