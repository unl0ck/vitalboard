from datetime import date

from vitalboard.metrics.base import Aggregation
from vitalboard.samples.series import Day, TimeRange, bucketize, next_end, summarize, window


def day(text: str, value: float) -> Day:
    return Day(date.fromisoformat(text), value, value, value, {"deep": value, "asleep_at": "23:00"})


def test_windows() -> None:
    end = date(2026, 1, 5)
    assert window(TimeRange.DAY, end).starts == (end,)
    assert window(TimeRange.WEEK, end).first == date(2025, 12, 30)
    assert len(window(TimeRange.MONTH, end).starts) == 30
    half = window(TimeRange.HALF_YEAR, end)
    assert (len(half.starts), (half.last - half.first).days) == (26, 181)
    year = window(TimeRange.YEAR, end)
    assert (year.first, year.last, len(year.starts)) == (date(2025, 2, 1), date(2026, 1, 31), 12)
    leap = window(TimeRange.YEAR, date(2028, 2, 10))
    assert leap.last == date(2028, 2, 29)


def test_next_end() -> None:
    today = date(2026, 3, 10)
    assert next_end(TimeRange.WEEK, today, today) is None
    assert next_end(TimeRange.WEEK, date(2026, 3, 1), today) == date(2026, 3, 8)
    assert next_end(TimeRange.WEEK, date(2026, 3, 8), today) == today
    assert next_end(TimeRange.YEAR, date(2025, 2, 28), date(2027, 1, 1)) == date(2026, 2, 28)
    assert next_end(TimeRange.YEAR, date(2026, 3, 1), today) is None


def test_buckets_leave_gaps_and_average() -> None:
    span = window(TimeRange.YEAR, date(2026, 1, 5))
    points = bucketize([day("2025-03-01", 2), day("2025-03-02", 4), day("2026-01-01", 9)], span)
    assert [(p.at, p.value, p.low, p.high, p.days) for p in points] == [
        ("2025-03-01", 3, 2, 4, 2),
        ("2026-01-01", 9, 9, 9, 1),
    ]
    assert points[0].extra == {"deep": 3}


def test_summary_kinds() -> None:
    days = [day("2026-01-01", 2), day("2026-01-02", 4)]
    average = summarize(days, Aggregation.SUM, TimeRange.WEEK)
    latest = summarize(days, Aggregation.LATEST, TimeRange.WEEK)
    total = summarize(days[:1], Aggregation.SUM, TimeRange.DAY)
    assert average is not None and latest is not None and total is not None
    assert (average.kind, average.value) == ("average", 3)
    assert (latest.kind, latest.value) == ("latest", 4)
    assert (total.kind, total.value) == ("total", 2)
    assert summarize([], Aggregation.SUM, TimeRange.WEEK) is None
