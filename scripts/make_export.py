#!/usr/bin/env python3
"""Erzeugt einen großen, erfundenen Apple-Export zum Messen.

Aufruf: scripts/make_export.py --years 3 export.zip
"""

import argparse
import random
import zipfile
from datetime import datetime, timedelta

HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<HealthData locale="de_DE">\n'
TYPES = [
    ("StepCount", "count", 20, 900, 60),
    ("HeartRate", "count/min", 55, 150, 700),
    ("ActiveEnergyBurned", "kcal", 1, 30, 150),
    ("DistanceWalkingRunning", "km", 0, 1, 50),
]


def records(day: datetime, rng: random.Random) -> list[str]:
    lines = []
    for kind, unit, low, high, per_day in TYPES:
        for number in range(per_day):
            start = day + timedelta(seconds=number * 86400 // per_day + rng.randrange(30))
            end = start + timedelta(seconds=30)
            lines.append(
                f'<Record type="HKQuantityTypeIdentifier{kind}" sourceName="Apple Watch" '
                f'unit="{unit}" startDate="{start:%Y-%m-%d %H:%M:%S} +0100" '
                f'endDate="{end:%Y-%m-%d %H:%M:%S} +0100" value="{rng.uniform(low, high):.2f}"/>'
            )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    parser.add_argument("--years", type=int, default=3)
    args = parser.parse_args()
    rng = random.Random(1)
    first = datetime(2026, 1, 1) - timedelta(days=365 * args.years)
    total = 0
    with (
        zipfile.ZipFile(args.target, "w", zipfile.ZIP_DEFLATED) as archive,
        archive.open("apple_health_export/export.xml", "w", force_zip64=True) as file,
    ):
        file.write(HEAD.encode())
        for number in range(365 * args.years):
            lines = records(first + timedelta(days=number), rng)
            total += len(lines)
            file.write(("\n".join(lines) + "\n").encode())
        file.write(b"</HealthData>\n")
    print(f"{total} Einträge")


if __name__ == "__main__":
    main()
