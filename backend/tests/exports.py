"""Kleine, erfundene Apple-Exporte für die Tests."""

HEAD = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [
<!ELEMENT HealthData (ExportDate|Record)*>
<!ATTLIST Record type CDATA #REQUIRED startDate
]>
<HealthData locale="de_DE">
"""
WATCH = 'sourceName="Apple Watch von Anna"'


def when(text: str) -> str:
    return f"2026-01-{text}:00 +0100"


def record(
    kind: str, start: str, end: str, value: str = "", unit: str = "", source: str = WATCH
) -> str:
    prefix = "Category" if kind in ("SleepAnalysis", "MindfulSession") else "Quantity"
    extra = (f' value="{value}"' if value else "") + (f' unit="{unit}"' if unit else "")
    return (
        f'<Record type="HK{prefix}TypeIdentifier{kind}" {source} '
        f'startDate="{when(start)}" endDate="{when(end)}"{extra}/>'
    )


def export(*parts: str) -> bytes:
    return (HEAD + "\n".join(parts) + "\n</HealthData>\n").encode()


SAMPLE = export(
    record("StepCount", "05T08:00", "05T08:10", "800", "count"),
    record("StepCount", "05T08:00", "05T08:10", "700", "count", 'sourceName="Annas iPhone"'),
    record("OxygenSaturation", "05T09:00", "05T09:00", "0.97", "%"),
    record("DistanceWalkingRunning", "05T08:00", "05T08:10", "1", "mi"),
    record("SleepAnalysis", "05T23:00", "06T01:00", "HKCategoryValueSleepAnalysisAsleepCore"),
    record("SleepAnalysis", "06T01:00", "06T02:00", "HKCategoryValueSleepAnalysisAsleepDeep"),
    record("SleepAnalysis", "06T02:00", "06T02:30", "HKCategoryValueSleepAnalysisAsleep"),
    record("MindfulSession", "05T12:00", "05T12:10"),
    record("HeadphoneBattery", "05T12:00", "05T12:10", "1"),
    record("StepCount", "05T10:00", "05T10:10", "viele", "count"),
    '<Correlation type="HKCorrelationTypeIdentifierBloodPressure">',
    record("BloodPressureSystolic", "05T07:00", "05T07:00", "121", "mmHg"),
    "</Correlation>",
    record("BloodPressureSystolic", "05T07:00", "05T07:00", "121", "mmHg"),
    f'<Workout workoutActivityType="HKWorkoutActivityTypeRunning" duration="30" '
    f'durationUnit="min" {WATCH} startDate="{when("05T17:00")}" endDate="{when("05T17:30")}">'
    '<WorkoutStatistics type="HKQuantityTypeIdentifierDistanceWalkingRunning" sum="5.1" '
    'unit="km"/>'
    '<WorkoutStatistics type="HKQuantityTypeIdentifierHeartRate" average="150" minimum="95" '
    'maximum="172" unit="count/min"/></Workout>',
    f'<Workout workoutActivityType="HKWorkoutActivityTypeCycling" duration="10" '
    f'durationUnit="min" totalDistance="3" totalDistanceUnit="km" totalEnergyBurned="80" '
    f'totalEnergyBurnedUnit="kcal" {WATCH} startDate="{when("06T17:00")}" '
    f'endDate="{when("06T17:10")}"/>',
    '<ActivitySummary dateComponents="2026-01-05" activeEnergyBurned="512" '
    'activeEnergyBurnedGoal="500" activeEnergyBurnedUnit="kcal" appleExerciseTime="35" '
    'appleExerciseTimeGoal="30" appleStandHours="12" appleStandHoursGoal="12"/>',
)
