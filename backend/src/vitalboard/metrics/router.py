from dataclasses import asdict

from fastapi import APIRouter
from pydantic import BaseModel

from vitalboard.accounts.deps import CurrentUser
from vitalboard.metrics.base import Aggregation, Category
from vitalboard.metrics.registry import all_metrics

router = APIRouter(prefix="/metrics", tags=["metrics"])


class RangeOut(BaseModel):
    label: str
    low: float | None
    high: float | None


class ExplanationOut(BaseModel):
    what: str
    how: str
    ranges: list[RangeOut]
    source_name: str | None
    source_url: str | None


class MetricOut(BaseModel):
    id: str
    name: str
    category: Category
    unit: str
    decimals: int
    aggregation: Aggregation
    manual: bool
    higher_is_better: bool | None
    explanation: ExplanationOut


@router.get("")
async def list_metrics(user: CurrentUser) -> list[MetricOut]:
    return [MetricOut.model_validate(asdict(metric)) for metric in all_metrics().values()]
