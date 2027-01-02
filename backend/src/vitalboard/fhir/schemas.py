"""Nur die Felder einer FHIR-R4-Observation, die wir brauchen. Alles andere wird ignoriert."""

from typing import Any

from pydantic import BaseModel


class Coding(BaseModel):
    system: str | None = None
    code: str | None = None


class CodeableConcept(BaseModel):
    coding: list[Coding] = []


class Quantity(BaseModel):
    value: float | None = None
    unit: str | None = None
    code: str | None = None


class Component(BaseModel):
    code: CodeableConcept
    valueQuantity: Quantity | None = None


class Period(BaseModel):
    start: str | None = None
    end: str | None = None


class Reference(BaseModel):
    display: str | None = None


class Observation(BaseModel):
    id: str | None = None
    status: str
    code: CodeableConcept
    effectiveDateTime: str | None = None
    effectiveInstant: str | None = None
    effectivePeriod: Period | None = None
    valueQuantity: Quantity | None = None
    component: list[Component] = []
    device: Reference | None = None


class Entry(BaseModel):
    resource: dict[str, Any] | None = None


class Bundle(BaseModel):
    entry: list[Entry] = []
