"""Der einzige Weg, Messwerte zu speichern. Zweimal schreiben schadet nie."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select, text, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.aggregation import SourceKind
from vitalboard.samples.models import DailyRecord, Source

STAGING = """
CREATE TEMP TABLE IF NOT EXISTS staging (
    metric text, start_at timestamptz, end_at timestamptz, source_id int,
    value float8, low float8, high float8, external_id text
) ON COMMIT DELETE ROWS
"""
CLEAR = "TRUNCATE staging"
COPY = (
    "COPY staging (metric, start_at, end_at, source_id, value, low, high, external_id) FROM STDIN"
)
REPLACE = """
WITH gone AS (
    DELETE FROM samples s
    USING (SELECT DISTINCT metric, start_at, source_id FROM staging) n
    WHERE s.user_id = :user_id
      AND s.metric = n.metric AND s.start_at = n.start_at AND s.source_id = n.source_id
      AND NOT EXISTS (
          SELECT 1 FROM staging t
          WHERE t.metric = s.metric AND t.start_at = s.start_at AND t.end_at = s.end_at
            AND t.source_id = s.source_id AND t.value = s.value
      )
    RETURNING s.metric, s.start_at
)
SELECT metric, min(start_at), max(start_at) FROM gone GROUP BY metric
"""
INSERT = """
WITH added AS (
    INSERT INTO samples
        (user_id, metric, start_at, end_at, source_id, value, low, high, external_id)
    SELECT :user_id, metric, start_at, end_at, source_id, value, low, high, external_id
    FROM staging
    ON CONFLICT DO NOTHING
    RETURNING metric, start_at
)
SELECT metric, count(*) AS added, min(start_at) AS first, max(start_at) AS last
FROM added GROUP BY metric
"""


@dataclass(frozen=True, slots=True)
class SampleRow:
    metric: str
    start: datetime
    end: datetime
    value: float
    source_name: str
    source_kind: SourceKind
    low: float | None = None
    high: float | None = None
    external_id: str | None = None


@dataclass(slots=True)
class WriteResult:
    added: dict[str, int] = field(default_factory=dict)
    # Je Messgröße der Zeitraum, dessen Tageswerte neu berechnet werden müssen.
    ranges: dict[str, tuple[datetime, datetime]] = field(default_factory=dict)

    def extend(self, metric: str, first: datetime, last: datetime) -> None:
        if current := self.ranges.get(metric):
            first, last = min(first, current[0]), max(last, current[1])
        self.ranges[metric] = (first, last)

    def merge(self, other: WriteResult) -> None:
        for metric, count in other.added.items():
            self.added[metric] = self.added.get(metric, 0) + count
        for metric, (first, last) in other.ranges.items():
            self.extend(metric, first, last)


def source_kind(name: str, device: str = "") -> SourceKind:
    for word, kind in (("watch", SourceKind.WATCH), ("iphone", SourceKind.PHONE)):
        if word in device.lower() or word in name.lower():
            return kind
    return SourceKind.OTHER


def _clean(rows: Sequence[SampleRow], *, replace: bool) -> list[SampleRow]:
    metrics = all_metrics()
    horizon = datetime.now(UTC) + timedelta(days=1)
    kept: dict[tuple[object, ...], SampleRow] = {}
    for row in rows:
        metric = metrics.get(row.metric)
        if metric is None or not metric.valid[0] <= row.value <= metric.valid[1]:
            continue
        if row.end < row.start or row.start > horizon:
            continue
        key: tuple[object, ...] = (row.metric, row.start, row.source_name, row.source_kind)
        # Beim Ersetzen gewinnt der letzte Wert je Beginn, sonst zählt jeder einmal.
        if not replace:
            key = (*key, row.end, round(row.value, 4))
        kept[key] = row
    return list(kept.values())


async def source_ids(
    db: AsyncSession, user_id: int, sources: set[tuple[str, SourceKind]]
) -> dict[tuple[str, str], int]:
    """Legt fehlende Quellen an und liefert die ID je (Name, Art)."""
    wanted = sorted((name[:120], str(kind)) for name, kind in sources)
    await db.execute(
        insert(Source)
        .values([{"user_id": user_id, "name": n, "kind": k} for n, k in wanted])
        .on_conflict_do_nothing()
    )
    found = await db.execute(
        select(Source.name, Source.kind, Source.id).where(
            Source.user_id == user_id, tuple_(Source.name, Source.kind).in_(wanted)
        )
    )
    return {(name, kind): ident for name, kind, ident in found}


@dataclass(frozen=True, slots=True)
class RingsRow:
    day: date
    move: float
    move_goal: float
    exercise: float
    exercise_goal: float
    stand: float
    stand_goal: float


async def write_rings(db: AsyncSession, user_id: int, rows: Sequence[RingsRow]) -> None:
    """Ringe sind fertige Tageswerte von Apple und gehen direkt nach daily."""
    low, high = all_metrics()["activity_rings"].valid
    values = {
        row.day: {
            "user_id": user_id,
            "metric": "activity_rings",
            "day": row.day,
            "value": row.move,
            "low": row.move,
            "high": row.move,
            "count": 1,
            "extra": {k: v for k, v in asdict(row).items() if k != "day"},
        }
        for row in rows
        if low <= row.move <= high
    }
    if not values:
        return
    statement = insert(DailyRecord).values(list(values.values()))
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=["user_id", "metric", "day"],
            set_={name: statement.excluded[name] for name in ("value", "low", "high", "extra")},
        )
    )


async def write_samples(
    db: AsyncSession, user_id: int, rows: Sequence[SampleRow], *, replace: bool = False
) -> WriteResult:
    result = WriteResult()
    cleaned = _clean(rows, replace=replace)
    if not cleaned:
        return result
    sources = await source_ids(db, user_id, {(r.source_name, r.source_kind) for r in cleaned})
    await db.execute(text(STAGING))
    await db.execute(text(CLEAR))

    connection = await db.connection()
    raw = (await connection.get_raw_connection()).driver_connection
    assert raw is not None  # noqa: S101 - nur für die Typprüfung
    async with raw.cursor() as cursor, cursor.copy(COPY) as copy:
        for row in cleaned:
            await copy.write_row(
                (
                    row.metric,
                    row.start,
                    row.end,
                    sources[row.source_name[:120], str(row.source_kind)],
                    round(row.value, 4),
                    row.low,
                    row.high,
                    row.external_id,
                )
            )

    if replace:
        for metric, first, last in await db.execute(text(REPLACE), {"user_id": user_id}):
            result.extend(metric, first, last)
    for metric, added, first, last in await db.execute(text(INSERT), {"user_id": user_id}):
        result.added[metric] = added
        result.extend(metric, first, last)
    return result
