"""Speichert Trainings. Ein zweites Mal ergänzt nur leere Felder."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import uuid7

from sqlalchemy import Boolean, func, literal_column
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.samples.aggregation import SourceKind
from vitalboard.samples.writer import source_ids
from vitalboard.workouts.models import Workout, WorkoutDetail

OPTIONAL = (
    "energy_kcal",
    "distance_m",
    "elevation_m",
    "steps",
    "hr_avg",
    "hr_min",
    "hr_max",
    "title",
)


@dataclass(frozen=True, slots=True)
class WorkoutRow:
    sport: str
    start: datetime
    end: datetime
    duration_s: float
    source_name: str
    source_kind: SourceKind
    energy_kcal: float | None = None
    distance_m: float | None = None
    elevation_m: float | None = None
    steps: float | None = None
    hr_avg: float | None = None
    hr_min: float | None = None
    hr_max: float | None = None
    title: str | None = None
    external_id: str | None = None
    # [[zeit, lat, lon, höhe], …] und [[zeit, bpm], …]
    route: list[Any] | None = None
    heart_rate: list[Any] | None = None


async def write_workouts(db: AsyncSession, user_id: int, rows: Sequence[WorkoutRow]) -> int:
    """Liefert die Zahl der neuen Trainings."""
    rows = [row for row in rows if row.end >= row.start]
    if not rows:
        return 0
    sources = await source_ids(db, user_id, {(r.source_name, r.source_kind) for r in rows})
    added = 0
    for row in rows:
        values = {
            "id": uuid7(),
            "user_id": user_id,
            "sport": row.sport,
            "start_at": row.start,
            "end_at": row.end,
            "duration_s": row.duration_s,
            "source_id": sources[row.source_name[:120], str(row.source_kind)],
            "external_id": row.external_id,
            **{name: getattr(row, name) for name in OPTIONAL},
        }
        if row.title:
            values["title"] = row.title[:400]
        statement = insert(Workout).values(values)
        statement = statement.on_conflict_do_update(
            index_elements=["user_id", "sport", "start_at", "end_at"],
            set_={
                name: func.coalesce(getattr(Workout, name), statement.excluded[name])
                for name in OPTIONAL
            },
        )
        # xmax = 0 heißt: neu eingefügt, nicht aktualisiert.
        returning = statement.returning(Workout.id, literal_column("(xmax = 0)", Boolean))
        workout_id, inserted = (await db.execute(returning)).one()
        added += bool(inserted)
        if row.route or row.heart_rate:
            detail = insert(WorkoutDetail).values(
                workout_id=workout_id, route=row.route, heart_rate=row.heart_rate
            )
            await db.execute(
                detail.on_conflict_do_update(
                    index_elements=["workout_id"],
                    set_={
                        "route": func.coalesce(WorkoutDetail.route, detail.excluded.route),
                        "heart_rate": func.coalesce(
                            WorkoutDetail.heart_rate, detail.excluded.heart_rate
                        ),
                    },
                )
            )
    return added
