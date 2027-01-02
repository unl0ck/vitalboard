"""HAE-Format auf unsere Messgrößen. Ohne Datenbank.

Alle Werte bekommen external_id „fr:…“, damit der Sync-Stand nur zählt, was die
App selbst geliefert hat.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from vitalboard.imports.parsers.sports import from_apple
from vitalboard.metrics.base import Aggregation, Metric
from vitalboard.metrics.registry import all_metrics, by_hae_name
from vitalboard.metrics.units import convert
from vitalboard.samples.aggregation import SourceKind, Stage
from vitalboard.samples.writer import RingsRow, SampleRow, source_kind
from vitalboard.sync.freereps.schemas import Data
from vitalboard.workouts.writer import WorkoutRow

APPLE_HEALTH = "Apple Health"
HAE = "Health Auto Export"
# FreeReps schickt diese trotz Summe als Einzelwerte.
SINGLE_VALUES = {"water", "caffeine", "daylight"}
HAE_STAGES = {
    "in bed": Stage.IN_BED,
    "asleep": Stage.ASLEEP,
    "awake": Stage.AWAKE,
    "core": Stage.CORE,
    "deep": Stage.DEEP,
    "rem": Stage.REM,
}
SUMMARIZED_SLEEP = "In Health Auto Export bitte „Summarize Data“ ausschalten"


@dataclass(slots=True)
class Mapped:
    # Werden nur ergänzt.
    samples: list[SampleRow] = field(default_factory=list)
    # Stundensummen und Mittel ersetzen den früheren Stand.
    replaced: list[SampleRow] = field(default_factory=list)
    workouts: list[WorkoutRow] = field(default_factory=list)
    rings: list[RingsRow] = field(default_factory=list)
    rejected: int = 0
    skipped: int = 0
    messages: set[str] = field(default_factory=set)


def parse_date(text: str) -> datetime:
    """Liest „2026-01-05 08:00:00 +0100“."""
    return datetime.fromisoformat(text[:19] + text[20:])


def _source(point: dict[str, Any], ios_app: bool) -> tuple[str, SourceKind]:
    name = str(point.get("source_name") or point.get("source") or "") or HAE
    return name, source_kind(name)


def _external(point: dict[str, Any], hae_name: str) -> str:
    return f"fr:{point.get('source_uuid') or point.get('id') or hae_name}"[:80]


def _value(metric: Metric, raw: Any, units: str, ios_app: bool) -> float:
    value = float(raw)
    if metric.unit == "%":
        # FreeReps sendet Anteile, Health Auto Export Prozentwerte.
        return value * 100 if ios_app else value
    if metric.id == "mindful_minutes":
        return value
    converted = convert(value, units or metric.unit, metric)
    if converted is None:
        raise ValueError("Einheit passt nicht")
    return converted


def _row(
    metric: Metric,
    start: datetime,
    end: datetime,
    value: float,
    source: tuple[str, SourceKind],
    external: str,
    low: float | None = None,
    high: float | None = None,
) -> SampleRow:
    if not metric.valid[0] <= value <= metric.valid[1]:
        raise ValueError("Wert unplausibel")
    return SampleRow(
        metric.id, start, end, value, *source, low=low, high=high, external_id=external
    )


def _point(
    result: Mapped, metric: Metric, hae_name: str, units: str, point: dict[str, Any], ios_app: bool
) -> None:
    start = parse_date(point["date"])
    source = _source(point, ios_app)
    external = _external(point, hae_name)
    if metric.aggregation is Aggregation.SUM and metric.id not in SINGLE_VALUES:
        # Stundensummen, von Apple schon um Doppelte bereinigt.
        result.replaced.append(
            _row(
                metric,
                start,
                start + timedelta(hours=1),
                _value(metric, point["qty"], units, ios_app),
                (APPLE_HEALTH, SourceKind.MERGED_HOUR),
                external,
            )
        )
        return
    if point.get("Avg"):
        low, high = point.get("Min"), point.get("Max")
        result.replaced.append(
            _row(
                metric,
                start,
                start,
                _value(metric, point["Avg"], units, ios_app),
                source,
                external,
                None if low is None else _value(metric, low, units, ios_app),
                None if high is None else _value(metric, high, units, ios_app),
            )
        )
        return
    value = _value(metric, point["qty"], units, ios_app)
    result.samples.append(_row(metric, start, start, value, source, external))


def _blood_pressure(result: Mapped, point: dict[str, Any], ios_app: bool) -> None:
    at = parse_date(point["date"])
    source = _source(point, ios_app)
    external = _external(point, "blood_pressure")
    for name, key in (
        ("blood_pressure_systolic", "systolic"),
        ("blood_pressure_diastolic", "diastolic"),
    ):
        metric = all_metrics()[name]
        result.samples.append(_row(metric, at, at, float(point[key]), source, external))


def _hae_sleep(result: Mapped, point: dict[str, Any], ios_app: bool) -> None:
    if "totalSleep" in point:
        result.skipped += 1
        result.messages.add(SUMMARIZED_SLEEP)
        return
    stage = HAE_STAGES[str(point["value"]).lower()]
    result.samples.append(
        _row(
            all_metrics()["sleep"],
            parse_date(point["startDate"]),
            parse_date(point["endDate"]),
            stage,
            _source(point, ios_app),
            _external(point, "sleep_analysis"),
        )
    )


def _category(result: Mapped, item: dict[str, Any], ios_app: bool) -> None:
    kind = str(item["type"]).removeprefix("HKCategoryTypeIdentifier")
    start, end = parse_date(item["start_date"]), parse_date(item["end_date"])
    if kind == "SleepAnalysis":
        metric, value = all_metrics()["sleep"], float(Stage(int(item["value"])))
    elif kind == "MindfulSession":
        metric = all_metrics()["mindful_minutes"]
        value = (end - start).total_seconds() / 60
    else:
        result.skipped += 1
        return
    result.samples.append(
        _row(metric, start, end, value, _source(item, ios_app), _external(item, kind))
    )


def _quantity(item: dict[str, Any], key: str, metric_id: str) -> float | None:
    part = item.get(key)
    if not part:
        return None
    metric = all_metrics()[metric_id]
    return convert(float(part["qty"]), part.get("units") or metric.unit, metric)


def _workout(item: dict[str, Any], ios_app: bool) -> WorkoutRow:
    start, end = parse_date(item["start"]), parse_date(item["end"])
    name, kind = _source(item, ios_app)
    heart = item.get("heartRate") or {}
    distance = _quantity(item, "distance", "distance_walking_running")
    elevation = item.get("elevationUp")
    return WorkoutRow(
        sport=from_apple(str(item.get("name", ""))),
        start=start,
        end=end,
        duration_s=float(item.get("duration") or (end - start).total_seconds()),
        source_name=name,
        source_kind=kind,
        energy_kcal=_quantity(item, "activeEnergyBurned", "active_energy"),
        distance_m=None if distance is None else round(distance * 1000, 2),
        elevation_m=float(elevation["qty"]) if elevation else None,
        hr_avg=_quantity(heart, "avg", "heart_rate"),
        hr_min=_quantity(heart, "min", "heart_rate"),
        hr_max=_quantity(heart, "max", "heart_rate"),
        external_id=_external(item, "workout"),
        heart_rate=[
            [parse_date(p["date"]).isoformat(), p["Avg"]] for p in item.get("heartRateData") or []
        ]
        or None,
        route=[
            [p.get("timestamp"), p["latitude"], p["longitude"], p.get("altitude")]
            for p in (item.get("route") or [])[:20_000]
        ]
        or None,
    )


def _rings(item: dict[str, Any]) -> RingsRow | None:
    goal = float(item.get("active_energy_goal") or 0)
    if goal <= 0:
        return None
    return RingsRow(
        day=date.fromisoformat(str(item["date"])[:10]),
        move=float(item.get("active_energy") or 0),
        move_goal=goal,
        exercise=float(item.get("exercise_time") or 0),
        exercise_goal=float(item.get("exercise_time_goal") or 0),
        stand=float(item.get("stand_hours") or 0),
        stand_goal=float(item.get("stand_hours_goal") or 0),
    )


# Was ein kaputter Eintrag auslösen kann.
BROKEN = (KeyError, ValueError, TypeError, AttributeError, OverflowError)


def map_data(data: Data, *, ios_app: bool) -> Mapped:
    result = Mapped()
    metrics = by_hae_name()
    for series in data.metrics:
        metric = metrics.get(series.name)
        for point in series.data:
            try:
                if series.name == "blood_pressure":
                    _blood_pressure(result, point, ios_app)
                elif series.name == "sleep_analysis":
                    _hae_sleep(result, point, ios_app)
                elif metric:
                    _point(result, metric, series.name, series.units, point, ios_app)
                else:
                    result.skipped += 1
            except BROKEN:
                result.rejected += 1
    for item in data.category_samples:
        try:
            _category(result, item, ios_app)
        except BROKEN:
            result.rejected += 1
    for item in data.workouts:
        try:
            result.workouts.append(_workout(item, ios_app))
        except BROKEN:
            result.rejected += 1
    for item in data.activity_summaries:
        try:
            if rings := _rings(item):
                result.rings.append(rings)
        except BROKEN:
            result.rejected += 1
    return result
