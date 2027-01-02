"""Arbeitet hochgeladene Dateien ab und räumt regelmäßig auf.

Es läuft genau ein Worker.
"""

import asyncio
import logging
import time
import zipfile
from collections import Counter
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from anyio import to_thread
from sqlalchemy import delete, func, select, update

from vitalboard import observability
from vitalboard.accounts.models import Invite, LoginSession, PasskeyChallenge
from vitalboard.accounts.service import now
from vitalboard.config import Settings, get_settings
from vitalboard.db import get_engine, get_sessionmaker
from vitalboard.imports.models import Import
from vitalboard.imports.parsers import apple_health, csv, fhir
from vitalboard.imports.parsers.base import MAX_INVALID_LINES, Batch, Parser
from vitalboard.imports.parsers.xml_stream import InvalidFileError
from vitalboard.samples.daily import rebuild_daily
from vitalboard.samples.writer import WriteResult, write_rings, write_samples
from vitalboard.workouts.writer import write_workouts

log = logging.getLogger("vitalboard.worker")
UNEXPECTED = "Unerwarteter Fehler beim Import"
PARSERS: dict[str, Parser] = {
    "apple_health": apple_health.parse,
    "csv": csv.parse,
    "fhir": fhir.parse,
}


def detect_format(path: Path) -> str:
    """Am Inhalt, nie am Dateinamen."""
    if zipfile.is_zipfile(path):
        return "apple_health"
    with path.open("rb") as file:
        head = file.read(4096).removeprefix(b"\xef\xbb\xbf").lstrip()
    if head.startswith((b"<?xml", b"<HealthData", b"<!DOCTYPE")):
        return "apple_health"
    if head.startswith(b"{"):
        return "fhir"
    return "csv"


class _Summary:
    def __init__(self, fmt: str) -> None:
        self.format = fmt
        self.read = 0
        self.invalid = 0
        self.invalid_lines: list[int] = []
        self.workouts = 0
        self.skipped: Counter[str] = Counter()
        self.written = WriteResult()

    def add(self, batch: Batch) -> None:
        self.read += batch.read
        self.invalid += batch.invalid
        self.invalid_lines = (self.invalid_lines + batch.invalid_lines)[:MAX_INVALID_LINES]
        self.skipped.update(batch.skipped_types)

    def as_dict(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "read": self.read,
            "added": sum(self.written.added.values()),
            "workouts": self.workouts,
            "metrics": self.written.added,
            "skipped_types": dict(self.skipped.most_common(50)),
            "invalid": self.invalid,
            "invalid_lines": self.invalid_lines,
        }


async def _set_progress(job_id: UUID, progress: int) -> None:
    async with get_sessionmaker()() as db:
        await db.execute(update(Import).where(Import.id == job_id).values(progress=progress))
        await db.commit()


async def _import(job_id: UUID, user_id: int, path: Path, settings: Settings) -> None:
    """Alles in einer Transaktion: Entweder ist alles da oder nichts."""
    fmt = await to_thread.run_sync(detect_format, path)
    summary = _Summary(fmt)
    progress = [0]

    def report(percent: int) -> None:
        progress[0] = percent

    batches = PARSERS[fmt](path, settings, report)
    shown = time.monotonic()
    async with get_sessionmaker()() as db:
        try:
            while batch := await to_thread.run_sync(next, batches, None):
                summary.add(batch)
                summary.written.merge(await write_samples(db, user_id, batch.samples))
                summary.workouts += await write_workouts(db, user_id, batch.workouts)
                await write_rings(db, user_id, batch.rings)
                if time.monotonic() - shown > 1:
                    await _set_progress(job_id, progress[0])
                    shown = time.monotonic()
        finally:
            # Beendet auch den Lese-Thread, wenn das Schreiben scheitert.
            await to_thread.run_sync(getattr(batches, "close", lambda: None))
        for metric, (first, last) in summary.written.ranges.items():
            await rebuild_daily(db, user_id, metric, first, last, settings.tz)
        await db.execute(
            update(Import)
            .where(Import.id == job_id)
            .values(status="done", progress=100, result=summary.as_dict(), finished_at=func.now())
        )
        await db.commit()


async def _fail(job_id: UUID, message: str) -> None:
    async with get_sessionmaker()() as db:
        await db.execute(
            update(Import)
            .where(Import.id == job_id)
            .values(status="failed", error=message[:500], finished_at=func.now())
        )
        await db.commit()


async def run_next(settings: Settings) -> bool:
    """Bearbeitet den ältesten wartenden Auftrag. False, wenn keiner wartet."""
    async with get_sessionmaker()() as db:
        oldest = (
            select(Import.id)
            .where(Import.status == "queued")
            .order_by(Import.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        claimed = (
            await db.execute(
                update(Import)
                .where(Import.id == oldest)
                .values(status="running", started_at=func.now())
                .returning(Import.id, Import.user_id)
            )
        ).one_or_none()
        await db.commit()
    if claimed is None:
        return False

    job_id, user_id = claimed
    log.info("Import %s gestartet", job_id)
    path = settings.upload_dir / str(job_id)
    try:
        with observability.tracer.start_as_current_span("import"):
            await _import(job_id, user_id, path, settings)
        log.info("Import %s fertig", job_id)
    except InvalidFileError as error:
        log.warning("Import %s abgelehnt: %s", job_id, error)
        await _fail(job_id, str(error))
    except Exception as error:
        # Nur die Art des Fehlers: Die Meldung könnte Gesundheitswerte enthalten.
        log.error("Import %s fehlgeschlagen: %s", job_id, type(error).__name__)
        await _fail(job_id, UNEXPECTED)
    finally:
        path.unlink(missing_ok=True)
    return True


async def fail_interrupted(settings: Settings) -> None:
    """Nach einem Neustart. Nicht neu einreihen: Eine Datei, die den Worker zum
    Absturz bringt, würde das sonst endlos tun."""
    async with get_sessionmaker()() as db:
        gone = await db.scalars(
            update(Import)
            .where(Import.status == "running")
            .values(
                status="failed",
                error="Der Import wurde unterbrochen. Bitte lade die Datei erneut hoch.",
                finished_at=func.now(),
            )
            .returning(Import.id)
        )
        for job_id in gone.all():
            (settings.upload_dir / str(job_id)).unlink(missing_ok=True)
        await db.commit()


async def clean_up(settings: Settings) -> None:
    async with get_sessionmaker()() as db:
        idle = now() - timedelta(days=settings.session_idle_days)
        await db.execute(
            delete(LoginSession).where(
                (LoginSession.expires_at < now()) | (LoginSession.last_seen_at < idle)
            )
        )
        for model in (Invite, PasskeyChallenge):
            await db.execute(delete(model).where(model.expires_at < now()))
        waiting = await db.scalars(
            select(Import.id).where(Import.status.in_(("queued", "running")))
        )
        keep = {str(ident) for ident in waiting}
        await db.commit()
    if settings.upload_dir.is_dir():
        # Eine Stunde Schonfrist: Ein Upload hat noch keinen Auftrag.
        old = time.time() - 3600
        for path in settings.upload_dir.iterdir():
            if path.stem not in keep and path.stat().st_mtime < old:
                path.unlink(missing_ok=True)


async def work_forever() -> None:
    settings = get_settings()
    log.info("Worker gestartet")
    await fail_interrupted(settings)
    cleaned = 0.0
    try:
        while True:
            if time.monotonic() - cleaned > 3600:
                await clean_up(settings)
                cleaned = time.monotonic()
            if not await run_next(settings):
                await asyncio.sleep(2)
    finally:
        await get_engine().dispose()
