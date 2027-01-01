from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from vitalboard.accounts.deps import CurrentUser
from vitalboard.db import Db
from vitalboard.workouts.models import Workout, WorkoutDetail

router = APIRouter(prefix="/workouts", tags=["workouts"])


class WorkoutOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sport: str
    start_at: datetime
    end_at: datetime
    duration_s: float
    energy_kcal: float | None
    distance_m: float | None
    elevation_m: float | None
    steps: float | None
    hr_avg: float | None
    hr_min: float | None
    hr_max: float | None
    title: str | None


class WorkoutFull(WorkoutOut):
    route: list[Any] | None = None
    heart_rate: list[Any] | None = None


@router.get("")
async def list_workouts(
    user: CurrentUser,
    db: Db,
    before: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[WorkoutOut]:
    query = (
        select(Workout)
        .where(Workout.user_id == user.id)
        .order_by(Workout.start_at.desc())
        .limit(limit)
    )
    if before:
        query = query.where(Workout.start_at < before)
    return [WorkoutOut.model_validate(row) for row in await db.scalars(query)]


@router.get("/{workout_id}")
async def get_workout(workout_id: UUID, user: CurrentUser, db: Db) -> WorkoutFull:
    workout = await db.scalar(
        select(Workout).where(Workout.id == workout_id, Workout.user_id == user.id)
    )
    if workout is None:
        raise HTTPException(404, "Training nicht gefunden")
    full = WorkoutFull.model_validate(workout)
    if detail := await db.get(WorkoutDetail, workout_id):
        full.route, full.heart_rate = detail.route, detail.heart_rate
    return full
