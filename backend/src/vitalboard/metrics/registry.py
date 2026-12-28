"""Findet alle Messgrößen in definitions/ von selbst."""

import pkgutil
from functools import lru_cache
from importlib import import_module

from vitalboard.metrics import definitions
from vitalboard.metrics.base import Metric


@lru_cache
def all_metrics() -> dict[str, Metric]:
    metrics: dict[str, Metric] = {}
    for module in pkgutil.iter_modules(definitions.__path__):
        metric = import_module(f"{definitions.__name__}.{module.name}").METRIC
        if not isinstance(metric, Metric) or metric.id != module.name:
            raise RuntimeError(f"definitions/{module.name}.py: METRIC.id muss {module.name} sein")
        metrics[metric.id] = metric
    return metrics


@lru_cache
def by_apple_type() -> dict[str, Metric]:
    return {m.apple: m for m in all_metrics().values() if m.apple}


@lru_cache
def by_hae_name() -> dict[str, Metric]:
    return {m.hae: m for m in all_metrics().values() if m.hae}


@lru_cache
def by_loinc() -> dict[str, Metric]:
    return {m.loinc: m for m in all_metrics().values() if m.loinc}
