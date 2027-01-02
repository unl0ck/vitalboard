"""Eigene Daten als FHIR-R4-Bundle, stückweise erzeugt."""

import json
from collections.abc import AsyncIterator
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import select

from vitalboard.db import get_sessionmaker
from vitalboard.metrics.base import Category, Metric
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.models import DailyRecord, SampleRecord, Source

LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
CATEGORY = "http://terminology.hl7.org/CodeSystem/observation-category"
PRESSURE = ("blood_pressure_systolic", "blood_pressure_diastolic")
PRESSURE_PANEL = "85354-9"
# Die FHIR-Vitalzeichenprofile verlangen zusätzlich den allgemeinen Code. Er steht
# an zweiter Stelle, damit beim Einlesen die genauere Messgröße gewinnt.
ALSO_REQUIRED = {"oxygen_saturation": "2708-6", "resting_heart_rate": "8867-4"}
# Diese Messgrößen gehen als Einzelwerte hinaus, alle anderen als Tageswerte.
SINGLE = ("body_mass", "blood_glucose", *PRESSURE)


def _quantity(metric: Metric, value: float) -> dict[str, Any]:
    return {"value": value, "unit": metric.unit, "system": UCUM, "code": metric.ucum}


def _code(code: str, text: str, *more: str) -> dict[str, Any]:
    return {"coding": [{"system": LOINC, "code": c} for c in (code, *more)], "text": text}


def observation(
    key: str, metric: Metric, effective: str, subject: str, **body: Any
) -> dict[str, Any]:
    category = (
        "activity" if metric.category in (Category.ACTIVITY, Category.SLEEP) else "vital-signs"
    )
    return {
        "fullUrl": f"urn:uuid:{uuid5(NAMESPACE_URL, key)}",
        "resource": {
            "resourceType": "Observation",
            "status": "final",
            "category": [{"coding": [{"system": CATEGORY, "code": category}]}],
            "subject": {"display": subject},
            "effectiveDateTime": effective,
            **body,
        },
    }


def simple(key: str, metric: Metric, effective: str, subject: str, value: float) -> dict[str, Any]:
    assert metric.loinc is not None  # noqa: S101 - vorher gefiltert
    return observation(
        key,
        metric,
        effective,
        subject,
        code=_code(
            metric.loinc,
            metric.name,
            *filter(None, [ALSO_REQUIRED.get(metric.id)]),
        ),
        valueQuantity=_quantity(metric, value),
    )


def pressure(key: str, effective: str, subject: str, values: dict[str, float]) -> dict[str, Any]:
    metrics = all_metrics()
    parts = [
        {
            "code": _code(metrics[name].loinc or "", metrics[name].name),
            "valueQuantity": _quantity(metrics[name], values[name]),
        }
        for name in PRESSURE
    ]
    return observation(
        key,
        metrics[PRESSURE[0]],
        effective,
        subject,
        code=_code(PRESSURE_PANEL, "Blutdruck"),
        component=parts,
    )


async def _entries(
    user_id: int, subject: str, tz: ZoneInfo, first: date | None, last: date | None
) -> AsyncIterator[dict[str, Any]]:
    metrics = {k: m for k, m in all_metrics().items() if m.loinc}
    daily = (
        select(DailyRecord.metric, DailyRecord.day, DailyRecord.value)
        .where(
            DailyRecord.user_id == user_id,
            DailyRecord.metric.in_(metrics.keys() - set(SINGLE)),
        )
        .order_by(DailyRecord.metric, DailyRecord.day)
    )
    single = (
        select(
            SampleRecord.metric,
            SampleRecord.start_at,
            SampleRecord.value,
            SampleRecord.source_id,
        )
        .join(Source, Source.id == SampleRecord.source_id)
        .where(SampleRecord.user_id == user_id, SampleRecord.metric.in_(SINGLE))
        .order_by(SampleRecord.start_at, SampleRecord.source_id)
    )
    if first:
        daily = daily.where(DailyRecord.day >= first)
        single = single.where(SampleRecord.start_at >= datetime.combine(first, time(), tz))
    if last:
        daily = daily.where(DailyRecord.day <= last)
        single = single.where(
            SampleRecord.start_at < datetime.combine(last + timedelta(days=1), time(), tz)
        )

    async with get_sessionmaker()() as db:
        async for name, day, value in await db.stream(daily):
            yield simple(f"{user_id}/{name}/{day}", metrics[name], day.isoformat(), subject, value)

        # Blutdruck: Werte mit gleicher Zeit und Quelle gehören zusammen.
        open_pair: dict[str, float] = {}
        moment: tuple[datetime, int] | None = None

        def loose() -> list[dict[str, Any]]:
            if moment is None:
                return []
            at = moment[0].astimezone(tz).isoformat()
            if len(open_pair) == 2:
                return [pressure(f"{user_id}/bp/{at}/{moment[1]}", at, subject, open_pair)]
            return [
                simple(f"{user_id}/{n}/{at}", metrics[n], at, subject, v)
                for n, v in open_pair.items()
            ]

        async for name, start, value, source in await db.stream(single):
            if name in PRESSURE:
                if moment != (start, source):
                    for entry in loose():
                        yield entry
                    open_pair.clear()
                    moment = (start, source)
                open_pair[name] = value
            else:
                at = start.astimezone(tz).isoformat()
                yield simple(f"{user_id}/{name}/{at}", metrics[name], at, subject, value)
        for entry in loose():
            yield entry


async def bundle(
    user_id: int, subject: str, tz: ZoneInfo, first: date | None, last: date | None
) -> AsyncIterator[str]:
    stamp = json.dumps(datetime.now(tz).isoformat(timespec="seconds"))
    yield f'{{"resourceType":"Bundle","type":"collection","timestamp":{stamp},"entry":['
    separator = ""
    async for entry in _entries(user_id, subject, tz, first, last):
        yield separator + json.dumps(entry, ensure_ascii=False)
        separator = ","
    yield "]}"
