"""Rechnet Werte in die Einheit der Messgröße um."""

from vitalboard.metrics.base import Metric

_COUNT = {"count": 1.0}
_PER_MINUTE = {"count/min": 1.0, "bpm": 1.0, "breaths/min": 1.0, "/min": 1.0, "count/s": 60.0}
_DECIBEL = {"dBASPL": 1.0, "dB": 1.0}

# Zieleinheit (Metric.unit) -> Quelleinheit -> Faktor
FACTORS: dict[str, dict[str, float]] = {
    "Schritte": _COUNT,
    "Stockwerke": _COUNT,
    "km": {"km": 1.0, "m": 0.001, "mi": 1.609344, "yd": 0.0009144},
    "kcal": {"kcal": 1.0, "Cal": 1.0, "kJ": 0.2390057, "cal": 0.001},
    "min": {"min": 1.0, "s": 1 / 60, "hr": 60.0, "h": 60.0},
    "h": {"h": 1.0, "hr": 1.0, "min": 1 / 60},
    "bpm": _PER_MINUTE,
    "/min": _PER_MINUTE,
    "ms": {"ms": 1.0, "s": 1000.0},
    "kg": {"kg": 1.0, "g": 0.001, "lb": 0.45359237, "st": 6.35029318},
    "kg/m²": {"count": 1.0, "kg/m2": 1.0, "kg/m²": 1.0},
    "cm": {"cm": 1.0, "m": 100.0, "ft": 30.48, "in": 2.54, "mm": 0.1},
    "%": {"%": 1.0},
    "°C": {"degC": 1.0, "°C": 1.0, "Cel": 1.0},
    "mg/dl": {
        "mg/dL": 1.0,
        "mg/dl": 1.0,
        "mmol/L": 18.0156,
        "mmol<180.1558800000541>/L": 18.0156,
    },
    "ml": {"mL": 1.0, "ml": 1.0, "L": 1000.0, "l": 1000.0, "fl_oz_us": 29.5735},
    "g": {"g": 1.0, "mg": 0.001},
    "mg": {"mg": 1.0, "g": 1000.0, "mcg": 0.001},
    "dB": _DECIBEL,
    "mmHg": {"mmHg": 1.0, "mm[Hg]": 1.0, "kPa": 7.50062},
    "ml/kg/min": {"mL/min·kg": 1.0, "mL/kg/min": 1.0, "mL/kg·min": 1.0, "ml/(kg·min)": 1.0},
}


def convert(value: float, unit: str, metric: Metric) -> float | None:
    """None, wenn die Einheit nicht zur Messgröße passt."""
    if unit == metric.unit:
        return value
    if metric.unit == "°C" and unit in ("degF", "°F"):
        return (value - 32) * 5 / 9
    factor = FACTORS.get(metric.unit, {}).get(unit)
    return None if factor is None else value * factor
