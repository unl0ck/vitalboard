"""Feste Sätze zu den Zahlen. Nie Ursachen behaupten, nie bewerten."""

from vitalboard.insights.statistics import Correlation, Direction, Trend
from vitalboard.metrics.base import Metric


def number(value: float, decimals: int) -> str:
    """Deutsches Format: 8.123 und 81,4."""
    text = f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))
    return text.rstrip("0").rstrip(",") if decimals else text


def quantity(value: float, metric: Metric) -> str:
    if metric.unit == "h":
        hours, minutes = divmod(round(value * 60), 60)
        return f"{hours} Std. {minutes} Min." if hours else f"{minutes} Min."
    text = number(value, metric.decimals)
    return text if metric.unit == metric.name else f"{text} {metric.unit}"


def trend_text(metric: Metric, trend: Trend) -> str:
    # „Name: …“ statt „Name steigt“, sonst stimmt bei „Schritte“ die Grammatik nicht.
    if trend.direction is Direction.STABLE:
        return f"{metric.name}: seit {trend.weeks} Wochen stabil."
    word = "steigend" if trend.direction is Direction.RISING else "sinkend"
    percent = (
        f" ({number(abs(trend.change_percent), 0)} %)" if trend.change_percent is not None else ""
    )
    return (
        f"{metric.name}: seit {trend.weeks} Wochen {word}, "
        f"insgesamt um {quantity(abs(trend.change), metric)}{percent}."
    )


def unusual_text(metric: Metric, value: float, low: float, high: float) -> str:
    word = "mehr" if value > high else "weniger"
    return (
        f"{metric.name}: zuletzt {quantity(value, metric)}. Das ist {word} als an den meisten "
        f"Tagen (üblich: {quantity(low, metric)} bis {quantity(high, metric)})."
    )


# (erste, zweite, Versatz) -> Satzanfang, Wort bei „mehr“, Wort bei „weniger“
PAIRS: dict[tuple[str, str, int], tuple[str, str, str]] = {
    ("sleep", "resting_heart_rate", 0): (
        "Nach längeren Nächten ist dein Ruhepuls",
        "höher",
        "niedriger",
    ),
    ("sleep", "heart_rate_variability", 0): (
        "Nach längeren Nächten ist deine Herzfrequenzvariabilität",
        "höher",
        "niedriger",
    ),
    ("exercise_minutes", "sleep", 1): (
        "Nach Tagen mit mehr Training schläfst du",
        "länger",
        "kürzer",
    ),
    ("exercise_minutes", "resting_heart_rate", 1): (
        "Nach Tagen mit mehr Training ist dein Ruhepuls",
        "höher",
        "niedriger",
    ),
    ("caffeine", "sleep", 1): ("Nach Tagen mit mehr Koffein schläfst du", "länger", "kürzer"),
    ("steps", "sleep", 1): ("Nach Tagen mit mehr Schritten schläfst du", "länger", "kürzer"),
    ("daylight", "sleep", 1): ("Nach Tagen mit mehr Tageslicht schläfst du", "länger", "kürzer"),
}


def correlation_text(pair: tuple[str, str, int], found: Correlation) -> str:
    start, more, less = PAIRS[pair]
    strength = "deutlich" if abs(found.rho) >= 0.5 else "etwas"
    word = more if found.rho > 0 else less
    return f"{start} {strength} {word}. Das zeigt einen Zusammenhang, keine Ursache."
