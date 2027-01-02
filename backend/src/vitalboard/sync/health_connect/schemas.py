"""Was HealthLog Sync schickt. Unbekannte Felder werden ignoriert."""

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

RecordId = Annotated[
    str,
    StringConstraints(
        pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
        to_lower=True,
    ),
]
Offset = Annotated[int, Field(ge=-64800, le=64800)]
Text = Annotated[str, Field(max_length=4000)]


class Device(BaseModel):
    manufacturer: Annotated[str, Field(max_length=64)] | None = None
    model: Annotated[str, Field(max_length=64)] | None = None


class HeartSample(BaseModel):
    time: AwareDatetime
    bpm: float


class Stage(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    stage: int


class Totals(BaseModel):
    energyKcal: float | None = None
    distanceM: float | None = None
    steps: float | None = None
    elevationM: float | None = None
    heartRateMin: float | None = None
    heartRateAvg: float | None = None
    heartRateMax: float | None = None
    pauseSec: float | None = None


class RoutePoint(BaseModel):
    time: AwareDatetime
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]
    alt: float | None = None


class Record(BaseModel):
    id: RecordId
    type: str
    package: Annotated[str, Field(max_length=255)] | None = None
    deviceType: int | None = None
    device: Device | None = None
    time: AwareDatetime | None = None
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None
    fields: dict[str, float | str | None] = {}
    height: float | None = None
    samples: Annotated[list[HeartSample], Field(max_length=5000)] = []
    stages: Annotated[list[Stage], Field(max_length=5000)] = []
    exerciseType: int | None = None
    title: Text | None = None
    totals: Totals | None = None
    route: Annotated[list[RoutePoint], Field(max_length=2000)] = []


class DayTotal(BaseModel):
    metric: str
    day: date
    value: Annotated[float, Field(ge=0)]
    computedAt: AwareDatetime | None = None


class HourValue(BaseModel):
    metric: str
    hour: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}$")]
    zoneOffsetSeconds: Offset
    avg: float
    min: float
    max: float


class Batch(BaseModel):
    """Einträge bleiben zunächst roh: Ein kaputter darf die anderen nicht aufhalten."""

    phase: Literal["live", "backfill"]
    records: list[dict[str, Any]] = []
    aggregates: list[dict[str, Any]] = []
    deletes: list[str] = []


class PairRequest(BaseModel):
    code: Annotated[str, Field(pattern=r"^hcp_[0-9a-f]{32}$")]
    installId: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{16,128}$")]
    deviceModel: Annotated[str, Field(min_length=1, max_length=128)] = "Android"
    appVersion: Annotated[str, Field(min_length=1, max_length=32)] = "unbekannt"
