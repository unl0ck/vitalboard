from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from vitalboard.db import Base


class Workout(Base):
    __tablename__ = "workouts"
    __table_args__ = (
        UniqueConstraint("user_id", "sport", "start_at", "end_at"),
        Index("ix_workouts_user_id_start_at", "user_id", "start_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    sport: Mapped[str] = mapped_column(String(40))
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    duration_s: Mapped[float]
    energy_kcal: Mapped[float | None]
    distance_m: Mapped[float | None]
    elevation_m: Mapped[float | None]
    steps: Mapped[float | None]
    hr_avg: Mapped[float | None]
    hr_min: Mapped[float | None]
    hr_max: Mapped[float | None]
    title: Mapped[str | None] = mapped_column(String(400))
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str | None] = mapped_column(String(80))


class WorkoutDetail(Base):
    """Verlauf und Strecke, getrennt damit Listen schnell bleiben."""

    __tablename__ = "workout_details"

    workout_id: Mapped[UUID] = mapped_column(
        ForeignKey("workouts.id", ondelete="CASCADE"), primary_key=True
    )
    route: Mapped[list[Any] | None] = mapped_column(JSONB)
    heart_rate: Mapped[list[Any] | None] = mapped_column(JSONB)
