"""Makes sample/trips.csv: two hours of invented trips, the same on every run.

Zone 132 gets a rush in the second hour, so there is always something to detect.
This is a stand-in until the sample of real trips is added.
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

START = datetime(2023, 1, 10, 7, 0)
ZONES = [43, 48, 79, 132, 138, 142, 161, 162, 186, 230, 236, 237]

rng = random.Random(7)
pickups = [(rng.uniform(0, 120), rng.choice(ZONES)) for _ in range(1000)]
pickups += [(rng.uniform(70, 100), 132) for _ in range(120)]

with open(Path(__file__).with_name("trips.csv"), "w", newline="", encoding="utf-8") as f:
    out = csv.writer(f, lineterminator="\n")
    out.writerow(["trip_id", "pickup_at", "zone_id", "miles"])
    for i, (minute, zone) in enumerate(sorted(pickups), start=1):
        at = START + timedelta(seconds=round(minute * 60))
        out.writerow([f"t{i:05d}", at.isoformat(), zone, round(rng.uniform(0.5, 12), 2)])
