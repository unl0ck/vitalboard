"""Erfundene Daten zum Ausprobieren und für Bildschirmfotos."""

import random
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.metrics.base import Aggregation
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.aggregation import SourceKind, Stage
from vitalboard.samples.daily import rebuild_daily
from vitalboard.samples.models import DailyRecord
from vitalboard.samples.writer import (
    RingsRow,
    SampleRow,
    WriteResult,
    write_rings,
    write_samples,
)
from vitalboard.workouts.writer import WorkoutRow, write_workouts

SOURCE = "Demo Watch"
# Übliche Tageswerte (bei Summen) oder Messwerte mit ihrer Streuung.
TYPICAL: dict[str, tuple[float, float]] = {
    "steps": (7800, 2500),
    "distance_walking_running": (5.6, 1.8),
    "distance_cycling": (4, 3),
    "flights_climbed": (9, 4),
    "active_energy": (480, 150),
    "basal_energy": (1650, 60),
    "exercise_minutes": (34, 20),
    "vo2_max": (41, 0.8),
    "heart_rate": (74, 9),
    "resting_heart_rate": (58, 3),
    "walking_heart_rate": (96, 5),
    "heart_rate_variability": (46, 11),
    "heart_rate_variability_rmssd": (38, 9),
    "heart_rate_recovery": (28, 5),
    "blood_pressure_systolic": (118, 6),
    "blood_pressure_diastolic": (74, 5),
    "wrist_temperature": (35.6, 0.25),
    "body_mass": (78, 0.5),
    "body_mass_index": (24.1, 0.15),
    "body_fat": (19, 0.6),
    "lean_body_mass": (63, 0.4),
    "height": (180, 0),
    "waist": (86, 1),
    "oxygen_saturation": (97, 1),
    "respiratory_rate": (14, 0.8),
    "body_temperature": (36.6, 0.2),
    "blood_glucose": (96, 9),
    "water": (1900, 400),
    "dietary_energy": (2250, 250),
    "dietary_protein": (95, 18),
    "dietary_carbohydrates": (250, 45),
    "dietary_fat": (80, 15),
    "caffeine": (190, 80),
    "mindful_minutes": (8, 5),
    "daylight": (75, 35),
    "headphone_audio": (66, 5),
    "environmental_audio": (58, 6),
}
# Seltene Messungen: alle so viele Tage.
EVERY = {
    "vo2_max": 6,
    "body_mass": 2,
    "body_mass_index": 2,
    "body_fat": 4,
    "lean_body_mass": 4,
    "height": 200,
    "waist": 14,
    "body_temperature": 20,
    "blood_glucose": 3,
    "blood_pressure_systolic": 3,
    "blood_pressure_diastolic": 3,
}
HOURLY = {"steps", "distance_walking_running", "active_energy", "heart_rate"}


def _samples(day: date, index: int, rng: random.Random, tz: ZoneInfo) -> Iterator[SampleRow]:
    def at(hour: float) -> datetime:
        return datetime.combine(day, time(), tz) + timedelta(hours=hour)

    def row(metric: str, start: datetime, end: datetime, value: float) -> SampleRow:
        low, high = all_metrics()[metric].valid
        return SampleRow(metric, start, end, min(max(value, low), high), SOURCE, SourceKind.WATCH)

    weekend = 0.75 if day.weekday() >= 5 else 1.0
    for metric, (middle, spread) in TYPICAL.items():
        if index % EVERY.get(metric, 1):
            continue
        value = max(rng.gauss(middle, spread), 0)
        # Ein sanfter Trend, damit die Auswertung etwas zu finden hat.
        if metric in ("resting_heart_rate", "body_mass"):
            value += index * -0.008 + 2.5
        if all_metrics()[metric].aggregation is Aggregation.SUM:
            value *= weekend
        if metric in HOURLY:
            weights = [rng.random() for _ in range(15)]
            for hour, weight in zip(range(7, 22), weights, strict=True):
                if metric == "heart_rate":
                    yield row(metric, at(hour), at(hour), rng.gauss(middle, spread))
                else:
                    part = value * weight / sum(weights)
                    yield row(metric, at(hour), at(hour + 1), part)
        else:
            yield row(metric, at(8), at(8), value)

    moment = at(-1 + rng.gauss(0, 0.5))
    stages = [Stage.CORE, Stage.DEEP, Stage.CORE, Stage.REM] * 4 + [Stage.AWAKE]
    for stage in stages[: rng.randint(13, 17)]:
        length = timedelta(
            minutes=rng.uniform(5, 15) if stage is Stage.AWAKE else rng.uniform(18, 40)
        )
        yield row("sleep", moment, moment + length, stage)
        moment += length


async def fill(db: AsyncSession, user_id: int, tz: ZoneInfo, days: int = 400) -> None:
    if await db.scalar(select(DailyRecord.day).where(DailyRecord.user_id == user_id).limit(1)):
        raise ValueError("Das Konto hat schon Daten")
    rng = random.Random(7)  # noqa: S311 - Beispieldaten
    first = datetime.now(tz).date() - timedelta(days=days)
    written = WriteResult()
    samples: list[SampleRow] = []
    rings: list[RingsRow] = []
    workouts: list[WorkoutRow] = []
    for index in range(days):
        day = first + timedelta(days=index)
        samples += _samples(day, index, rng, tz)
        rings.append(
            RingsRow(
                day, rng.gauss(480, 130), 500, rng.gauss(34, 15), 30, min(rng.gauss(11, 2), 16), 12
            )
        )
        if day.weekday() in (1, 3, 6):
            sport = rng.choice(["running", "cycling", "strength", "swimming", "yoga"])
            start = datetime.combine(day, time(18), tz)
            minutes = rng.uniform(25, 70)
            distance = {"running": 160, "cycling": 350, "swimming": 40}.get(sport)
            workouts.append(
                WorkoutRow(
                    sport,
                    start,
                    start + timedelta(minutes=minutes),
                    minutes * 60,
                    SOURCE,
                    SourceKind.WATCH,
                    energy_kcal=minutes * rng.uniform(6, 11),
                    distance_m=distance * minutes if distance else None,
                    hr_avg=rng.gauss(138, 9),
                    hr_max=rng.gauss(168, 7),
                    heart_rate=[
                        [(start + timedelta(minutes=m)).isoformat(), round(rng.gauss(138, 12))]
                        for m in range(int(minutes))
                    ],
                )
            )
    # Gestern ist der letzte Tag, damit nichts in der Zukunft liegt.
    written.merge(await write_samples(db, user_id, samples))
    await write_rings(db, user_id, rings)
    await write_workouts(db, user_id, workouts)
    for metric, (start_at, end_at) in written.ranges.items():
        await rebuild_daily(db, user_id, metric, start_at, end_at, tz)
