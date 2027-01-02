from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from vitalboard.accounts.deps import Config, CurrentUser
from vitalboard.db import Db
from vitalboard.insights import service, texts
from vitalboard.insights.statistics import Direction
from vitalboard.metrics.base import Aggregation
from vitalboard.metrics.registry import all_metrics
from vitalboard.samples.models import DailyRecord

router = APIRouter(tags=["insights"])


class UsualOut(BaseModel):
    low: float
    high: float


class TrendOut(BaseModel):
    direction: Direction
    change: float
    change_percent: float | None
    weeks: int


class WeekdayOut(BaseModel):
    weekday: int
    value: float


class DayValueOut(BaseModel):
    day: date
    value: float


class RecordsOut(BaseModel):
    highest: DayValueOut
    lowest: DayValueOut


class MetricInsights(BaseModel):
    averages: dict[str, float | None]
    usual: UsualOut | None
    unusual: str | None
    trend: TrendOut | None
    weekdays: list[WeekdayOut]
    records: RecordsOut | None
    # Nur beim Schlaf: Streuung der Einschlafzeit in Minuten.
    regularity_minutes: float | None
    texts: list[str]


class HighlightOut(BaseModel):
    metric: str
    kind: str
    text: str


class CorrelationOut(BaseModel):
    first: str
    second: str
    rho: float
    days: int
    text: str


class Insights(BaseModel):
    highlights: list[HighlightOut]
    correlations: list[CorrelationOut]


@router.get("/metrics/{metric_id}/insights")
async def metric_insights(
    metric_id: str, user: CurrentUser, db: Db, settings: Config
) -> MetricInsights:
    if (metric := all_metrics().get(metric_id)) is None:
        raise HTTPException(404, "Diese Messgröße gibt es nicht")
    today = datetime.now(settings.tz).date()
    rows = (
        await db.execute(
            select(DailyRecord.day, DailyRecord.value, DailyRecord.extra)
            .where(DailyRecord.user_id == user.id, DailyRecord.metric == metric.id)
            .order_by(DailyRecord.day)
        )
    ).all()
    found = service.analyze(metric, {day: value for day, value, _ in rows}, today)

    regularity = None
    if metric.aggregation is Aggregation.SLEEP:
        since = today - timedelta(days=28)
        regularity = service.bedtime_spread(
            [extra["asleep_at"] for day, _, extra in rows if day > since and "asleep_at" in extra]
        )
    records = None
    if found.highest and found.lowest:
        records = RecordsOut(
            highest=DayValueOut(day=found.highest[0], value=found.highest[1]),
            lowest=DayValueOut(day=found.lowest[0], value=found.lowest[1]),
        )
    trend = found.trend
    return MetricInsights(
        averages=found.averages,
        usual=UsualOut(low=found.usual[0], high=found.usual[1]) if found.usual else None,
        unusual=found.unusual,
        trend=TrendOut(
            direction=trend.direction,
            change=trend.change,
            change_percent=trend.change_percent,
            weeks=trend.weeks,
        )
        if trend
        else None,
        weekdays=[WeekdayOut(weekday=w, value=v) for w, v in found.weekdays],
        records=records,
        regularity_minutes=regularity,
        texts=found.texts,
    )


@router.get("/insights")
async def insights(user: CurrentUser, db: Db, settings: Config) -> Insights:
    today = datetime.now(settings.tz).date()
    metrics = all_metrics()
    rows = await db.execute(
        select(DailyRecord.metric, DailyRecord.day, DailyRecord.value).where(
            DailyRecord.user_id == user.id,
            DailyRecord.day > today - timedelta(days=service.CORRELATION_DAYS + 2),
            DailyRecord.day <= today,
        )
    )
    series: defaultdict[str, dict[date, float]] = defaultdict(dict)
    for metric_id, day, value in rows:
        if metric_id in metrics:
            series[metric_id][day] = value
    analyses = {
        metric_id: service.analyze(metrics[metric_id], days, today)
        for metric_id, days in series.items()
        # Die Ringe wiederholen nur die Aktivitätsenergie.
        if metrics[metric_id].aggregation is not Aggregation.RINGS
    }
    return Insights(
        highlights=[
            HighlightOut(metric=h.metric, kind=h.kind, text=h.text)
            for h in service.highlights(analyses)
        ],
        correlations=[
            CorrelationOut(
                first=pair[0],
                second=pair[1],
                rho=found.rho,
                days=found.days,
                text=texts.correlation_text(pair, found),
            )
            for pair, found in service.correlations(series, metrics, today)
        ],
    )
