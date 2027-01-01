from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from vitalboard.samples.series import BucketKind, TimeRange


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DayOut(Out):
    day: date
    value: float
    low: float
    high: float
    extra: dict[str, Any]


class DayPoint(BaseModel):
    day: date
    value: float


class OverviewMetric(BaseModel):
    id: str
    latest: DayOut
    days: list[DayPoint]
    average_7: float | None
    average_28: float | None


class Overview(BaseModel):
    today: date
    metrics: list[OverviewMetric]
    last_import_at: datetime | None
    last_sync_at: datetime | None


class PointOut(Out):
    at: str
    value: float
    low: float
    high: float
    days: int
    extra: dict[str, Any]


class SummaryOut(Out):
    kind: str
    value: float
    low: float
    high: float
    days: int


class Segment(BaseModel):
    start: str
    end: str
    stage: int


class SeriesOut(BaseModel):
    metric: str
    range: TimeRange
    bucket: BucketKind
    first: date
    last: date
    points: list[PointOut]
    summary: SummaryOut | None
    previous_value: float | None
    previous_end: date
    next_end: date | None
    segments: list[Segment]


class EntryOut(BaseModel):
    start: datetime
    end: datetime
    value: float
    source: str
    manual: bool


class EntryIn(BaseModel):
    at: datetime
    value: float


class BloodPressureIn(BaseModel):
    at: datetime
    systolic: float
    diastolic: float
