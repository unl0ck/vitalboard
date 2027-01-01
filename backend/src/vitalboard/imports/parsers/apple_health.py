"""Liest den Export aus Apple Health, siehe docs/referenz/apple-export.md."""

import re
from collections.abc import Callable, Iterator
from datetime import date, datetime
from pathlib import Path

from vitalboard.config import Settings
from vitalboard.imports.parsers.base import BATCH_SIZE, Batch, Progress, threaded
from vitalboard.imports.parsers.sports import from_apple
from vitalboard.imports.parsers.xml_stream import parse_elements
from vitalboard.metrics.base import Aggregation, Metric
from vitalboard.metrics.registry import all_metrics, by_apple_type
from vitalboard.metrics.units import convert
from vitalboard.samples.aggregation import Stage
from vitalboard.samples.writer import RingsRow, SampleRow, source_kind
from vitalboard.workouts.writer import WorkoutRow

TYPE_PREFIX = re.compile(r"^HK(Quantity|Category|Data)TypeIdentifier")
SLEEP_STAGES = {
    "InBed": Stage.IN_BED,
    "Asleep": Stage.ASLEEP,
    "AsleepUnspecified": Stage.ASLEEP,
    "Awake": Stage.AWAKE,
    "AsleepCore": Stage.CORE,
    "AsleepDeep": Stage.DEEP,
    "AsleepREM": Stage.REM,
}


def parse_date(text: str) -> datetime:
    """Liest „2026-01-05 08:00:00 +0100“."""
    return datetime.fromisoformat(text[:19] + text[20:])


def _value(metric: Metric, attrs: dict[str, str], start: datetime, end: datetime) -> float:
    if metric.aggregation is Aggregation.SLEEP:
        return float(SLEEP_STAGES[attrs["value"].removeprefix("HKCategoryValueSleepAnalysis")])
    if metric.id == "mindful_minutes":
        return (end - start).total_seconds() / 60
    value = float(attrs["value"])
    # Apple speichert Anteile mit der Einheit „%“.
    if metric.unit == "%":
        return value * 100
    converted = convert(value, attrs.get("unit", metric.unit), metric)
    if converted is None:
        raise ValueError("Einheit passt nicht")
    return converted


def _sample(attrs: dict[str, str], batch: Batch) -> None:
    kind = TYPE_PREFIX.sub("", attrs["type"])
    metric = by_apple_type().get(kind)
    if metric is None:
        batch.skipped_types[kind] += 1
        return
    start, end = parse_date(attrs["startDate"]), parse_date(attrs["endDate"])
    value = _value(metric, attrs, start, end)
    if not metric.valid[0] <= value <= metric.valid[1]:
        raise ValueError("Wert unplausibel")
    name = attrs.get("sourceName") or "Apple Health"
    batch.samples.append(
        SampleRow(
            metric.id,
            start,
            end,
            value,
            name,
            source_kind(name, attrs.get("device", "")),
        )
    )


def _in_unit(value: str | None, unit: str | None, metric_id: str) -> float | None:
    if value is None:
        return None
    metric = all_metrics()[metric_id]
    return convert(float(value), unit or metric.unit, metric)


def _meters(value: str | None, unit: str | None) -> float | None:
    km = _in_unit(value, unit, "distance_walking_running")
    return None if km is None else km * 1000


def _statistics(attrs: dict[str, str]) -> dict[str, float]:
    kind = TYPE_PREFIX.sub("", attrs.get("type", ""))
    unit = attrs.get("unit")
    found: dict[str, float | None] = {}
    if kind == "ActiveEnergyBurned":
        found["energy_kcal"] = _in_unit(attrs.get("sum"), unit, "active_energy")
    elif kind.startswith("Distance"):
        found["distance_m"] = _meters(attrs.get("sum"), unit)
    elif kind == "StepCount":
        found["steps"] = _in_unit(attrs.get("sum"), unit, "steps")
    elif kind == "HeartRate":
        for name, source in (("hr_avg", "average"), ("hr_min", "minimum"), ("hr_max", "maximum")):
            found[name] = _in_unit(attrs.get(source), unit, "heart_rate")
    return {name: value for name, value in found.items() if value is not None}


def _workout(attrs: dict[str, str], statistics: dict[str, float]) -> WorkoutRow:
    start, end = parse_date(attrs["startDate"]), parse_date(attrs["endDate"])
    duration = _in_unit(attrs.get("duration"), attrs.get("durationUnit"), "exercise_minutes")
    # Ältere Exporte haben Energie und Strecke direkt am Training.
    old = {
        "energy_kcal": _in_unit(
            attrs.get("totalEnergyBurned"), attrs.get("totalEnergyBurnedUnit"), "active_energy"
        ),
        "distance_m": _meters(attrs.get("totalDistance"), attrs.get("totalDistanceUnit")),
    }
    values = {name: value for name, value in old.items() if value is not None} | statistics
    name = attrs.get("sourceName") or "Apple Health"
    return WorkoutRow(
        sport=from_apple(attrs["workoutActivityType"]),
        start=start,
        end=end,
        duration_s=duration * 60 if duration is not None else (end - start).total_seconds(),
        source_name=name,
        source_kind=source_kind(name, attrs.get("device", "")),
        energy_kcal=values.get("energy_kcal"),
        distance_m=values.get("distance_m"),
        steps=values.get("steps"),
        hr_avg=values.get("hr_avg"),
        hr_min=values.get("hr_min"),
        hr_max=values.get("hr_max"),
    )


def _rings(attrs: dict[str, str]) -> RingsRow | None:
    move_goal = float(attrs.get("activeEnergyBurnedGoal") or 0)
    if move_goal <= 0:
        return None
    move = _in_unit(
        attrs["activeEnergyBurned"], attrs.get("activeEnergyBurnedUnit"), "activity_rings"
    )
    if move is None:
        raise ValueError("Einheit passt nicht")
    goal = _in_unit(str(move_goal), attrs.get("activeEnergyBurnedUnit"), "activity_rings")
    return RingsRow(
        day=date.fromisoformat(attrs["dateComponents"]),
        move=move,
        move_goal=goal or move_goal,
        exercise=float(attrs.get("appleExerciseTime") or 0),
        exercise_goal=float(attrs.get("appleExerciseTimeGoal") or 0),
        stand=float(attrs.get("appleStandHours") or 0),
        stand_goal=float(attrs.get("appleStandHoursGoal") or 0),
    )


def _produce(path: Path, max_bytes: int, progress: Progress, emit: Callable[[Batch], None]) -> None:
    batch = Batch()
    correlation = 0
    workout: dict[str, str] | None = None
    statistics: dict[str, float] = {}

    def start(tag: str, attrs: dict[str, str]) -> None:
        nonlocal correlation, workout
        # Ein kaputter Eintrag darf nie den ganzen Import abbrechen.
        try:
            if tag == "Record":
                # Blutdruck steht zusätzlich auf oberster Ebene.
                if not correlation:
                    batch.read += 1
                    _sample(attrs, batch)
            elif tag == "Correlation":
                correlation += 1
            elif tag == "Workout":
                batch.read += 1
                workout = attrs
                statistics.clear()
            elif tag == "WorkoutStatistics" and workout is not None:
                statistics.update(_statistics(attrs))
            elif tag == "ActivitySummary":
                batch.read += 1
                if rings := _rings(attrs):
                    batch.rings.append(rings)
        except KeyError, ValueError, OverflowError:
            batch.invalid += 1

    def end(tag: str) -> None:
        nonlocal batch, correlation, workout
        if tag == "Correlation":
            correlation -= 1
        elif tag == "Workout" and workout is not None:
            try:
                batch.workouts.append(_workout(workout, statistics))
            except KeyError, ValueError, OverflowError:
                batch.invalid += 1
            workout = None
        if batch.rows >= BATCH_SIZE:
            emit(batch)
            batch = Batch()

    parse_elements(path, start, end, progress, max_bytes)
    emit(batch)


def parse(path: Path, settings: Settings, progress: Progress) -> Iterator[Batch]:
    limit = settings.max_unpacked_mb * 1024 * 1024
    return threaded(lambda emit: _produce(path, limit, progress, emit))
