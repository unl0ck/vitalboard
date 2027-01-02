"""Liest FHIR-R4-Observations, siehe docs/referenz/fhir.md."""

import re
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from vitalboard.config import Settings
from vitalboard.fhir.export import LOINC
from vitalboard.fhir.schemas import Bundle, CodeableConcept, Observation, Quantity
from vitalboard.imports.parsers.base import BATCH_SIZE, Batch, Progress
from vitalboard.imports.parsers.xml_stream import InvalidFileError
from vitalboard.metrics.base import Aggregation, Metric
from vitalboard.metrics.registry import all_metrics, by_loinc
from vitalboard.metrics.units import convert
from vitalboard.samples.aggregation import SourceKind
from vitalboard.samples.writer import SampleRow, source_kind

MAX_BYTES = 100 * 1024 * 1024
SOURCE = "FHIR-Import"
VALID_STATUS = {"final", "amended", "corrected"}
SLEEP_DURATION = "93832-4"
# Weitere übliche Codes für dieselben Größen.
ALSO = {
    "2708-6": "oxygen_saturation",
    "41950-7": "steps",
    "41979-6": "active_energy",
    "15074-8": "blood_glucose",
}
# UCUM-Schreibweisen, die convert nicht kennt.
UCUM = {
    "{steps}": "count",
    "{flights}": "count",
    "[lb_av]": "lb",
    "[degF]": "degF",
    "[in_i]": "in",
    "kcal_th": "kcal",
}
FULL_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _metric(concept: CodeableConcept) -> tuple[Metric | None, str | None]:
    """Erster bekannter LOINC-Code, sonst der erste unbekannte für die Statistik."""
    codes = [c.code for c in concept.coding if c.system in (None, LOINC) and c.code]
    for code in codes:
        if metric := by_loinc().get(code) or all_metrics().get(ALSO.get(code, "")):
            return metric, code
    return None, codes[0] if codes else "ohne Code"


def _value(metric: Metric, quantity: Quantity) -> float:
    if quantity.value is None:
        raise ValueError("ohne Wert")
    unit = quantity.code or quantity.unit or metric.unit
    converted = convert(quantity.value, UCUM.get(unit, unit), metric)
    if converted is None or not metric.valid[0] <= converted <= metric.valid[1]:
        raise ValueError("Wert passt nicht")
    return converted


def _moment(text: str, tz: ZoneInfo) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=tz)


def _when(item: Observation, metric: Metric, tz: ZoneInfo) -> tuple[datetime, datetime, bool]:
    """Beginn, Ende und ob es eine Tagessumme ist."""
    text = item.effectiveDateTime or item.effectiveInstant
    if period := item.effectivePeriod:
        if not period.start:
            raise ValueError("ohne Beginn")
        start = _moment(period.start, tz)
        return start, _moment(period.end, tz) if period.end else start, False
    if not text:
        raise ValueError("ohne Zeit")
    if FULL_DATE.match(text):
        day = date.fromisoformat(text)
        if metric.aggregation is Aggregation.SUM:
            return (
                datetime.combine(day, time(), tz),
                datetime.combine(day + timedelta(days=1), time(), tz),
                True,
            )
        noon = datetime.combine(day, time(12), tz)
        return noon, noon, False
    # Nur Jahr oder Monat sind zu ungenau.
    if "T" not in text:
        raise ValueError("Datum unvollständig")
    start = _moment(text, tz)
    return start, start, False


def _rows(item: Observation, tz: ZoneInfo, batch: Batch) -> None:
    parts: list[tuple[CodeableConcept, Quantity]] = [
        (c.code, c.valueQuantity) for c in item.component if c.valueQuantity
    ]
    if item.valueQuantity:
        parts.append((item.code, item.valueQuantity))
    if not parts:
        raise ValueError("ohne Wert")
    name = (item.device.display if item.device else None) or SOURCE
    for concept, quantity in parts:
        metric, code = _metric(concept)
        if metric is None or code == SLEEP_DURATION:
            # Aus einer Schlafdauer lassen sich keine Phasen machen.
            batch.skipped_types["Schlafdauer" if code == SLEEP_DURATION else f"LOINC {code}"] += 1
            continue
        value = _value(metric, quantity)
        start, end, is_day = _when(item, metric, tz)
        if end < start:
            raise ValueError("Ende vor Beginn")
        batch.samples.append(
            SampleRow(
                metric.id,
                start,
                end,
                value,
                name,
                SourceKind.MERGED_DAY if is_day else source_kind(name),
                external_id=f"fhir:{item.id}"[:80] if item.id else None,
            )
        )


def _resources(path: Path) -> list[dict[str, object]]:
    if path.stat().st_size > MAX_BYTES:
        raise InvalidFileError("FHIR-Dateien dürfen höchstens 100 MB groß sein")
    try:
        text = path.read_bytes().removeprefix(b"\xef\xbb\xbf")
        head = Bundle.model_validate_json(text)
        if head.entry:
            return [entry.resource for entry in head.entry if entry.resource]
        single = Observation.model_validate_json(text)
    except ValidationError as error:
        raise InvalidFileError("Die Datei ist kein FHIR-Bundle und keine Observation") from error
    return [single.model_dump() | {"resourceType": "Observation"}]


def parse(path: Path, settings: Settings, progress: Progress) -> Iterator[Batch]:
    resources = _resources(path)
    batch = Batch()
    for number, resource in enumerate(resources, start=1):
        kind = str(resource.get("resourceType"))
        batch.read += 1
        if kind != "Observation":
            batch.skipped_types[kind[:60]] += 1
            continue
        try:
            item = Observation.model_validate(resource)
            if item.status in VALID_STATUS:
                _rows(item, settings.tz, batch)
        except ValidationError, ValueError, OverflowError:
            batch.invalid += 1
        if batch.rows >= BATCH_SIZE:
            progress(min(99, number * 100 // len(resources)))
            yield batch
            batch = Batch()
    yield batch
