"""Health-Connect-Datensätze auf unsere Messgrößen. Ohne Datenbank."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.aggregation import SourceKind, Stage
from vitalboard.samples.writer import SampleRow
from vitalboard.sync.health_connect.schemas import DayTotal, HourValue, Record
from vitalboard.workouts.writer import WorkoutRow

SOURCE = "Health Connect"


class Rejected(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason


class Skipped(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason


def _same(value: float) -> float:
    return value


def _milli(value: float) -> float:
    return value / 1000


# Typ -> (Messgröße, Feld, Umrechnung)
SPOT: dict[str, tuple[tuple[str, str, Callable[[float], float]], ...]] = {
    "WeightRecord": (("body_mass", "weight", _milli),),
    "BodyFatRecord": (("body_fat", "percentage", _same),),
    "LeanBodyMassRecord": (("lean_body_mass", "mass", _milli),),
    "BloodPressureRecord": (
        ("blood_pressure_systolic", "systolic", _same),
        ("blood_pressure_diastolic", "diastolic", _same),
    ),
    "RestingHeartRateRecord": (("resting_heart_rate", "beats_per_minute", _same),),
    "HeartRateVariabilityRmssdRecord": (
        ("heart_rate_variability_rmssd", "heart_rate_variability_millis", _same),
    ),
    "OxygenSaturationRecord": (("oxygen_saturation", "percentage", _same),),
    "RespiratoryRateRecord": (("respiratory_rate", "rate", _same),),
    "BloodGlucoseRecord": (("blood_glucose", "level", lambda v: v * 18.0156),),
    "BodyTemperatureRecord": (("body_temperature", "temperature", _same),),
    "Vo2MaxRecord": (("vo2_max", "vo2_milliliters_per_minute_kilogram", _same),),
}
NUTRIENTS: tuple[tuple[str, str, float], ...] = (
    # „energy“ sind kleine Kalorien, Koffein kommt in Gramm.
    ("dietary_energy", "energy", 0.001),
    ("dietary_protein", "protein", 1),
    ("dietary_carbohydrates", "total_carbohydrate", 1),
    ("dietary_fat", "total_fat", 1),
    ("caffeine", "caffeine", 1000),
)
SESSION_METRICS = {
    "HeartRateRecord": "heart_rate",
    "SleepSessionRecord": "sleep",
    "MindfulnessSessionRecord": "mindful_minutes",
    "HeightRecord": "height",
    "NutritionRecord": "dietary_energy",
}
WANTED_TYPES = [*SPOT, *SESSION_METRICS, "ExerciseSessionRecord"]
METRIC_OF_TYPE = {t: rows[0][0] for t, rows in SPOT.items()} | SESSION_METRICS

SLEEP_STAGES = {
    1: Stage.AWAKE,
    2: Stage.ASLEEP,
    4: Stage.CORE,
    5: Stage.DEEP,
    6: Stage.REM,
    7: Stage.AWAKE,
}
DAY_TOTALS: dict[str, tuple[str, float]] = {
    "STEPS_COUNT_TOTAL": ("steps", 1),
    # Kleine Kalorien
    "ACTIVE_CALORIES_TOTAL": ("active_energy", 0.001),
    "BASAL_CALORIES_TOTAL": ("basal_energy", 0.001),
    "DISTANCE_TOTAL": ("distance_walking_running", 0.001),
    "FLOORS_CLIMBED_TOTAL": ("flights_climbed", 1),
    "HYDRATION_VOLUME_TOTAL": ("water", 1000),
}
HOURLY = {"HEART_RATE_BPM": "heart_rate", "OXYGEN_SATURATION_PCT": "oxygen_saturation"}
WANTED_AGGREGATES = [*DAY_TOTALS, *HOURLY]

_SPORT_CODES = {
    "badminton": (2,), "basketball": (5,), "cycling": (8, 9), "hiit": (10, 13, 36),
    "boxing": (11,), "dance": (16,), "elliptical": (25,), "golf": (32,), "mindfulness": (33,),
    "handball": (35,), "hiking": (37,), "martial_arts": (44,), "paddling": (46,),
    "pilates": (48,), "climbing": (51,), "rowing": (53, 54), "running": (56, 57),
    "sailing": (58,), "diving": (59,), "skating": (39, 60), "skiing": (61,),
    "snowboarding": (62,), "soccer": (64,), "stairs": (68, 69), "strength": (70, 81),
    "stretching": (71,), "surfing": (72,), "swimming": (73, 74), "table_tennis": (75,),
    "tennis": (76,), "volleyball": (78,), "walking": (79,), "yoga": (83,),
}  # fmt: skip
SPORTS = {code: sport for sport, codes in _SPORT_CODES.items() for code in codes}


@dataclass(frozen=True, slots=True)
class Mapped:
    samples: tuple[SampleRow, ...] = ()
    workout: WorkoutRow | None = None


def origin(record: Record) -> tuple[str, SourceKind]:
    device = record.device
    name = " ".join(filter(None, (device.manufacturer, device.model))) if device else ""
    kind = {1: SourceKind.WATCH, 2: SourceKind.PHONE}.get(record.deviceType or 0, SourceKind.OTHER)
    return name or record.package or SOURCE, kind


def _span(record: Record) -> tuple[datetime, datetime]:
    if record.start is None or record.end is None or record.end < record.start:
        raise Rejected("time_invalid")
    return record.start, record.end


def _instant(record: Record) -> datetime:
    if record.time is None:
        raise Rejected("time_invalid")
    return record.time


def _number(record: Record, field: str) -> float:
    value = record.fields.get(field)
    if not isinstance(value, int | float):
        raise Rejected("no_value")
    return float(value)


def map_record(record: Record) -> Mapped:
    external = f"hc:{record.id}"
    name, kind = origin(record)
    metrics = all_metrics()

    def row(metric: str, start: datetime, end: datetime, value: float) -> SampleRow:
        low, high = metrics[metric].valid
        if not low <= value <= high:
            raise Rejected("out_of_range")
        return SampleRow(metric, start, end, value, name, kind, external_id=external)

    if record.type in SPOT:
        at = _instant(record)
        return Mapped(
            tuple(
                row(metric, at, at, convert(_number(record, field)))
                for metric, field, convert in SPOT[record.type]
            )
        )
    if record.type == "HeightRecord":
        at = _instant(record)
        if record.height is None:
            raise Rejected("no_value")
        return Mapped((row("height", at, at, record.height * 100),))
    if record.type == "HeartRateRecord":
        found = []
        for sample in record.samples:
            if 20 <= sample.bpm <= 260:
                found.append(row("heart_rate", sample.time, sample.time, sample.bpm))
        if not found:
            raise Rejected("no_value")
        return Mapped(tuple(found))
    if record.type == "SleepSessionRecord":
        start, end = _span(record)
        stages = tuple(
            row("sleep", s.start, s.end, SLEEP_STAGES[s.stage])
            for s in record.stages
            if s.stage in SLEEP_STAGES and s.end >= s.start
        )
        # Ohne Phasen zählt die ganze Sitzung als geschlafen.
        return Mapped(stages or (row("sleep", start, end, Stage.ASLEEP),))
    if record.type == "MindfulnessSessionRecord":
        start, end = _span(record)
        return Mapped((row("mindful_minutes", start, end, (end - start).total_seconds() / 60),))
    if record.type == "NutritionRecord":
        start, end = _span(record)
        found = [
            row(metric, start, end, _number(record, field) * factor)
            for metric, field, factor in NUTRIENTS
            if isinstance(record.fields.get(field), int | float)
        ]
        if not found:
            raise Skipped("empty")
        return Mapped(tuple(found))
    if record.type == "ExerciseSessionRecord":
        start, end = _span(record)
        totals = record.totals
        pause = (totals.pauseSec or 0) if totals else 0
        return Mapped(
            workout=WorkoutRow(
                sport=SPORTS.get(record.exerciseType or 0, "other"),
                start=start,
                end=end,
                duration_s=max((end - start).total_seconds() - pause, 0),
                source_name=name,
                source_kind=kind,
                energy_kcal=totals.energyKcal if totals else None,
                distance_m=totals.distanceM if totals else None,
                elevation_m=totals.elevationM if totals else None,
                steps=totals.steps if totals else None,
                hr_avg=totals.heartRateAvg if totals else None,
                hr_min=totals.heartRateMin if totals else None,
                hr_max=totals.heartRateMax if totals else None,
                title=record.title or None,
                external_id=external,
                heart_rate=[[s.time.isoformat(), s.bpm] for s in record.samples] or None,
                route=[[p.time.isoformat(), p.lat, p.lon, p.alt] for p in record.route] or None,
            )
        )
    raise Skipped("type_not_wanted")


def day_total(total: DayTotal, tz: ZoneInfo) -> SampleRow:
    metric, factor = DAY_TOTALS[total.metric]
    computed = (total.computedAt or datetime.now(UTC)).astimezone(UTC)
    return SampleRow(
        metric,
        datetime.combine(total.day, time(), tz),
        datetime.combine(total.day + timedelta(days=1), time(), tz),
        total.value * factor,
        SOURCE,
        SourceKind.MERGED_DAY,
        external_id=f"{day_prefix(total)}{computed.isoformat(timespec='seconds')}",
    )


def day_prefix(total: DayTotal) -> str:
    return f"hcd:{total.metric}:{total.day.isoformat()}:"


def hour_value(value: HourValue) -> SampleRow:
    zone = timezone(timedelta(seconds=value.zoneOffsetSeconds))
    start = datetime.fromisoformat(f"{value.hour}:00").replace(tzinfo=zone)
    metric = HOURLY[value.metric]
    low, high = all_metrics()[metric].valid
    if not low <= value.avg <= high:
        raise Rejected("out_of_range")
    return SampleRow(
        metric,
        start,
        start + timedelta(hours=1),
        value.avg,
        SOURCE,
        SourceKind.OTHER,
        low=value.min,
        high=value.max,
        external_id=f"hch:{value.metric}:{value.hour}",
    )
