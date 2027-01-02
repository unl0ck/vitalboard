"""JSON von FreeReps und Health Auto Export. Alles außer „data“ ist optional."""

from typing import Any

from pydantic import BaseModel


class Metric(BaseModel):
    name: str
    units: str = ""
    data: list[dict[str, Any]] = []


class Data(BaseModel):
    """Einträge bleiben roh: Ein kaputter darf die anderen nicht aufhalten."""

    metrics: list[Metric] = []
    workouts: list[dict[str, Any]] = []
    category_samples: list[dict[str, Any]] = []
    activity_summaries: list[dict[str, Any]] = []


class Payload(BaseModel):
    data: Data


class TokenRequest(BaseModel):
    code: str
    code_verifier: str
