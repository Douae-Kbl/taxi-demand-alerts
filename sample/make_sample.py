"""Makes sample/trips.csv from the official New York yellow taxi records.

Takes every trip picked up between 7:00 and 9:00 on Tuesday 10 January 2023.
Needs: pip install pandas pyarrow. Downloads about 50 MB.

Source: NYC Taxi and Limousine Commission, TLC Trip Record Data
https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
"""

from pathlib import Path

import pandas as pd

URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2023-01.parquet"
START, END = pd.Timestamp("2023-01-10 07:00"), pd.Timestamp("2023-01-10 09:00")

NAMES = {
    "tpep_pickup_datetime": "pickup_at",
    "PULocationID": "zone_id",
    "trip_distance": "miles",
}

trips = pd.read_parquet(URL, columns=list(NAMES)).rename(columns=NAMES)
trips = trips[(trips.pickup_at >= START) & (trips.pickup_at < END)]
trips = trips.sort_values("pickup_at", kind="stable")

# The official records have no trip ID, so number them in pickup order.
trips.insert(0, "trip_id", [f"t{i:05d}" for i in range(1, len(trips) + 1)])
trips["pickup_at"] = trips.pickup_at.dt.strftime("%Y-%m-%dT%H:%M:%S")

trips.to_csv(Path(__file__).with_name("trips.csv"), index=False, lineterminator="\n")
print(f"{len(trips)} trips written")
