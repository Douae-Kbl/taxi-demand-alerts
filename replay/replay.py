"""Replays recorded taxi trips into Kafka, keeping the real gaps between pickups.

SPEED says how much faster than real life to go: 60 plays one hour in a minute.
"""

import csv
import json
import os
import sys
import time
from datetime import datetime

from confluent_kafka import Producer


def read_trips(path):
    """Yield trips in pickup order, as the messages we send."""
    # utf-8-sig also accepts files that start with a hidden byte order mark.
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r["pickup_at"])
    for row in rows:
        yield {
            "trip_id": row["trip_id"],
            "pickup_at": row["pickup_at"],
            "zone_id": int(row["zone_id"]),
            "miles": float(row["miles"]),
        }


def main():
    path = sys.argv[1]
    speed = float(os.environ.get("SPEED", "60"))
    failures = []

    def on_delivery(err, _msg):
        if err is not None:
            failures.append(str(err))

    producer = Producer(
        {
            "bootstrap.servers": os.environ["KAFKA_BOOTSTRAP"],
            "enable.idempotence": True,  # waits for all replicas, no duplicates on retry
        }
    )

    started = time.monotonic()
    first_pickup = None
    sent = 0
    for trip in read_trips(path):
        pickup = datetime.fromisoformat(trip["pickup_at"])
        first_pickup = first_pickup or pickup
        due = started + (pickup - first_pickup).total_seconds() / speed
        while (wait := due - time.monotonic()) > 0:
            producer.poll(min(wait, 0.5))

        producer.produce(
            "trips",
            key=str(trip["zone_id"]),
            value=json.dumps(trip),
            on_delivery=on_delivery,
        )
        producer.poll(0)
        sent += 1
        if sent % 1000 == 0:
            print(f"sent {sent} trips, taxi time {trip['pickup_at']}")

    unsent = producer.flush(30)
    if unsent or failures:
        sys.exit(f"{unsent} trips not sent, {len(failures)} rejected: {failures[:3]}")
    print(f"done, {sent} trips sent")


if __name__ == "__main__":
    main()
