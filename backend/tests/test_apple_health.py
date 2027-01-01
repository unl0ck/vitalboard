import zipfile
from pathlib import Path

import pytest

from tests.exports import SAMPLE, export, record
from vitalboard.config import get_settings
from vitalboard.imports.parsers import apple_health
from vitalboard.imports.parsers.base import Batch
from vitalboard.imports.parsers.sports import from_apple
from vitalboard.imports.parsers.xml_stream import InvalidFileError


def parse(tmp_path: Path, data: bytes, **settings: int) -> list[Batch]:
    path = tmp_path / "export"
    path.write_bytes(data)
    return list(
        apple_health.parse(path, get_settings().model_copy(update=settings), lambda _: None)
    )


def test_everything_is_read(tmp_path: Path) -> None:
    [batch] = parse(tmp_path, SAMPLE)
    values = {(s.metric, s.start.hour, s.source_name): s.value for s in batch.samples}
    assert values["oxygen_saturation", 9, "Apple Watch von Anna"] == pytest.approx(97)
    assert values["distance_walking_running", 8, "Apple Watch von Anna"] == pytest.approx(1.609344)
    assert values["mindful_minutes", 12, "Apple Watch von Anna"] == 10
    assert [s.value for s in batch.samples if s.metric == "sleep"] == [3, 4, 1]
    assert len([s for s in batch.samples if s.metric == "blood_pressure_systolic"]) == 1
    assert batch.skipped_types == {"HeadphoneBattery": 1}
    assert batch.invalid == 1

    run, ride = batch.workouts
    assert (run.sport, run.distance_m, run.hr_avg, run.duration_s) == ("running", 5100, 150, 1800)
    assert (ride.sport, ride.distance_m, ride.energy_kcal) == ("cycling", 3000, 80)
    [rings] = batch.rings
    assert (rings.move, rings.exercise, rings.stand) == (512, 35, 12)


def test_zip_takes_the_export_not_the_cda(tmp_path: Path) -> None:
    path = tmp_path / "export.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("apple_health_export/export_cda.xml", "x" * 100_000)
        archive.writestr("apple_health_export/Export.xml", SAMPLE)
    [batch] = list(apple_health.parse(path, get_settings(), lambda _: None))
    assert batch.samples


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"hallo",
        SAMPLE[:-200],
        SAMPLE.replace(b"<HealthData locale", b'<!DOCTYPE x [<!ENTITY a "b">]><HealthData locale'),
        SAMPLE.replace(b'value="800"', b'value="&boese;"'),
        b"PK\x03\x04" + b"\x00" * 100,
    ],
)
def test_broken_files_are_refused(tmp_path: Path, data: bytes) -> None:
    with pytest.raises(InvalidFileError):
        parse(tmp_path, data)


def test_size_limit(tmp_path: Path) -> None:
    rows = [record("StepCount", "05T08:00", "05T08:10", "1", "count")] * 20_000
    with pytest.raises(InvalidFileError, match="zu groß"):
        parse(tmp_path, export(*rows), max_unpacked_mb=1)


def test_large_files_arrive_in_batches(tmp_path: Path) -> None:
    rows = [record("StepCount", "05T08:00", "05T08:10", "1", "count")] * 45_000
    batches = parse(tmp_path, export(*rows))
    assert [len(b.samples) for b in batches] == [20_000, 20_000, 5_000]


def test_sport_names() -> None:
    assert from_apple("HKWorkoutActivityTypeTableTennis") == "table_tennis"
    assert from_apple("Mind and Body") == "mindfulness"
    assert from_apple("Quidditch") == "other"
