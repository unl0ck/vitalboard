from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from vitalboard.samples.aggregation import (
    Sample,
    SourceKind,
    Stage,
    average_day,
    latest_day,
    merge_day,
    night_of,
    sleep_night,
    sum_day,
    sum_hours,
)

TZ = ZoneInfo("Europe/Berlin")
WATCH, PHONE, HOUR = SourceKind.WATCH, SourceKind.PHONE, SourceKind.MERGED_HOUR


def at(hour: float, day: int = 5) -> datetime:
    return datetime(2026, 1, day, tzinfo=UTC) + timedelta(hours=hour)


def s(start: float, end: float, value: float, kind: SourceKind = WATCH, src: int = 0) -> Sample:
    return Sample(at(start), at(end), value, src or list(SourceKind).index(kind) + 1, kind)


def total(*samples: Sample) -> float:
    day = sum_day(samples)
    assert day is not None
    return day.value


def test_watch_wins_over_phone() -> None:
    assert total(s(8, 9, 1000), s(8, 9, 900, PHONE)) == 1000
    assert total(s(8, 9, 900, PHONE), s(8, 9, 1000)) == 1000  # Reihenfolge egal


def test_partly_covered_counts_partly() -> None:
    assert total(s(8, 9, 1000), s(8.5, 9.5, 600, PHONE)) == pytest.approx(1300)
    # Die Uhr liegt mitten im Abschnitt des Handys.
    assert total(s(8.25, 8.75, 100), s(8, 9, 800, PHONE)) == pytest.approx(500)


def test_same_source_never_hides_itself() -> None:
    assert total(s(8, 9, 100), s(8, 9, 50)) == 150


def test_neighbours_and_points() -> None:
    assert total(s(8, 9, 100), s(9, 10, 50, PHONE)) == 150
    assert total(s(8, 9, 100), s(8.5, 8.5, 7, PHONE)) == 100
    assert total(s(8, 9, 100), s(9, 9, 7, PHONE)) == 107


def test_merged_hours_replace_raw_values() -> None:
    assert total(s(8, 9, 1200, HOUR), s(8, 9, 1000), s(10, 11, 300)) == 1500


def test_day_totals() -> None:
    day = s(0, 24, 9000, SourceKind.MERGED_DAY)
    assert total(day, s(8, 9, 1000)) == 9000
    assert total(day, s(8, 9, 1000, HOUR)) == 1000
    assert total(day, s(0, 24, 9500, SourceKind.MERGED_DAY, src=99)) == 9500
    assert sum_hours([day], TZ) == {}


def test_manual_entries_always_add() -> None:
    assert total(s(8, 9, 1000, HOUR), s(8.5, 8.5, 5, SourceKind.MANUAL)) == 1005


def test_many_overlaps_keep_the_highest_priority() -> None:
    raw = [s(8 + i / 60, 8 + (i + 1) / 60, 10) for i in range(0, 60, 2)]
    parts = merge_day([*raw, s(8, 9, 600, PHONE)])
    assert sum(v for _, _, v in parts) == pytest.approx(300 + 300)


def test_hours_are_local_and_split() -> None:
    hours = sum_hours([s(8.5, 9.5, 100)], TZ)  # 09:30 bis 10:30 in Berlin
    assert hours == {9: pytest.approx(50), 10: pytest.approx(50)}


def test_average_is_not_dominated_by_workouts() -> None:
    rest = [s(8, 8, 60)]
    workout = [s(9 + i / 3600, 9 + i / 3600, 160) for i in range(600)]
    day = average_day([*rest, *workout])
    assert day is not None
    assert (day.value, day.low, day.high, day.count) == (110, 60, 160, 601)


def test_latest() -> None:
    day = latest_day([s(18, 18, 81), s(7, 7, 80)])
    assert day is not None
    assert (day.value, day.low, day.high) == (81, 80, 81)
    assert latest_day([]) is None


def test_night_belongs_to_the_day_of_waking() -> None:
    assert night_of(datetime(2026, 1, 5, 23, tzinfo=TZ), TZ) == date(2026, 1, 6)
    assert night_of(datetime(2026, 1, 6, 1, tzinfo=TZ), TZ) == date(2026, 1, 6)
    assert night_of(datetime(2026, 1, 5, 17, 59, tzinfo=TZ), TZ) == date(2026, 1, 5)
    # Zeitumstellung am 29.03.2026
    assert night_of(datetime(2026, 3, 28, 18, tzinfo=TZ), TZ) == date(2026, 3, 29)


def test_sleep_uses_one_source_and_the_longest_block() -> None:
    night = sleep_night(
        [
            s(22, 24, Stage.CORE),
            s(24, 25, Stage.DEEP),
            s(25, 25.5, Stage.AWAKE),
            s(25.5, 27, Stage.REM),
            s(36, 36.5, Stage.CORE),  # Mittagsschlaf
            s(21, 30, Stage.ASLEEP, PHONE),  # länger, aber ohne Phasen
        ],
        TZ,
    )
    assert night is not None
    assert night.value == pytest.approx(5)
    assert night.extra["core"] == pytest.approx(2.5)
    assert night.extra["awake"] == pytest.approx(0.5)
    assert (night.extra["asleep_at"], night.extra["awake_at"]) == ("23:00", "04:00")


def test_only_in_bed_is_no_sleep() -> None:
    assert sleep_night([s(22, 30, Stage.IN_BED)], TZ) is None
