"""Einfaches CSV-Format, siehe docs/referenz/csv.md."""

import csv
import io
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from vitalboard.config import Settings
from vitalboard.imports.parsers.base import BATCH_SIZE, MAX_INVALID_LINES, Batch, Progress
from vitalboard.imports.parsers.xml_stream import InvalidFileError
from vitalboard.metrics.base import Aggregation
from vitalboard.metrics.registry import all_metrics
from vitalboard.metrics.units import convert
from vitalboard.samples.aggregation import SourceKind
from vitalboard.samples.writer import SampleRow, source_kind

REQUIRED = ("metric", "start", "value")
COLUMNS = (*REQUIRED, "end", "unit", "source", "kind")
DEFAULT_SOURCE = "CSV-Import"
FORMULA_START = ("=", "+", "-", "@")


def protect(text: str) -> str:
    """Eine Tabellenkalkulation soll Quellennamen nie als Formel ausführen."""
    return f"'{text}" if text.startswith(FORMULA_START) else text


def unprotect(text: str) -> str:
    return text[1:] if text.startswith("'") and text[1:].startswith(FORMULA_START) else text


def _moment(text: str, tz: ZoneInfo) -> datetime:
    moment = datetime.fromisoformat(text.strip())
    return moment if moment.tzinfo else moment.replace(tzinfo=tz)


def _row(line: dict[str, str], comma: bool, tz: ZoneInfo) -> SampleRow:
    metric = all_metrics()[line["metric"].strip()]
    if metric.aggregation is Aggregation.RINGS:
        raise ValueError("Ringe lassen sich nicht importieren")
    start = _moment(line["start"], tz)
    end = _moment(line["end"], tz) if line.get("end", "").strip() else start
    text = line["value"].strip()
    value = float(text.replace(",", ".") if comma else text)
    unit = line.get("unit", "").strip()
    converted = convert(value, unit, metric) if unit else value
    if converted is None or not metric.valid[0] <= converted <= metric.valid[1] or end < start:
        raise ValueError("Wert passt nicht")
    source = unprotect(line.get("source", "").strip()) or DEFAULT_SOURCE
    kind = line.get("kind", "").strip()
    return SampleRow(
        metric.id,
        start,
        end,
        converted,
        source,
        SourceKind(kind) if kind else source_kind(source),
    )


def parse(path: Path, settings: Settings, progress: Progress) -> Iterator[Batch]:
    size = max(path.stat().st_size, 1)
    with path.open("rb") as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
        try:
            header = text.readline(4096)
            delimiter = ";" if header.count(";") > header.count(",") else ","
            names = [name.strip().lower() for name in header.strip().split(delimiter)]
            if not set(REQUIRED) <= set(names) or not set(names) <= set(COLUMNS):
                raise InvalidFileError(
                    "Die Datei ist weder ein Apple-Export noch ein CSV mit den Spalten "
                    "metric, start, value"
                )
            batch = Batch()
            reader = csv.DictReader(text, fieldnames=names, delimiter=delimiter, restval="")
            for number, line in enumerate(reader, start=2):
                batch.read += 1
                try:
                    batch.samples.append(_row(line, delimiter == ";", settings.tz))
                except KeyError, ValueError, OverflowError, AttributeError:
                    batch.invalid += 1
                    if len(batch.invalid_lines) < MAX_INVALID_LINES:
                        batch.invalid_lines.append(number)
                if batch.rows >= BATCH_SIZE:
                    progress(min(99, raw.tell() * 100 // size))
                    yield batch
                    batch = Batch()
            yield batch
        except (UnicodeDecodeError, csv.Error) as error:
            raise InvalidFileError("Die Datei ist keine lesbare Textdatei in UTF-8") from error
