"""The rules: what a valid trip is, and when a zone counts as busy.

Nothing here talks to Kafka or Cassandra, so it can be tested with plain rows.
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

TRIP_SCHEMA = "trip_id STRING, pickup_at TIMESTAMP, zone_id INT, miles DOUBLE"


def check_trips(messages: DataFrame) -> DataFrame:
    """Read each Kafka message and say what is wrong with it, if anything.

    Returns the original text (raw), the trip fields, and problem, which is
    null for a good trip.
    """
    raw = F.col("value").cast("string")
    return (
        messages.select(raw.alias("raw"), F.from_json(raw, TRIP_SCHEMA).alias("trip"))
        .select("raw", "trip.*")
        .withColumn(
            "problem",
            F.when(F.col("trip_id").isNull(), "no trip_id, or not readable as JSON")
            .when(F.col("pickup_at").isNull(), "pickup_at missing or not a time")
            .when(F.col("zone_id").isNull(), "zone_id missing or not a number")
            .when(F.col("miles").isNull(), "miles missing or not a number")
            .when(F.col("miles") < 0, "miles is negative"),
        )
    )


def good_trips(checked: DataFrame) -> DataFrame:
    return checked.where("problem IS NULL").drop("raw", "problem")


def bad_trips(checked: DataFrame) -> DataFrame:
    """Bad messages as Kafka values: the original text and the reason."""
    return checked.where("problem IS NOT NULL").select(
        F.to_json(F.struct("problem", "raw")).alias("value")
    )


def zone_demand(
    trips: DataFrame, window: str, slide: str, allowed_lateness: str, busy_trips: int
) -> DataFrame:
    """Count pickups per zone in overlapping time windows, each trip once.

    Spark remembers a trip ID for as long as it accepts late trips. A repeat
    that comes after that is dropped for being too late, so it is not counted
    either, and the memory needed stays small.
    """
    return (
        trips.withWatermark("pickup_at", allowed_lateness)
        .dropDuplicatesWithinWatermark(["trip_id"])
        .groupBy("zone_id", F.window("pickup_at", window, slide).alias("w"))
        .agg(F.count("*").alias("trips"), F.avg("miles").alias("avg_miles"))
        .select(
            "zone_id",
            F.col("w.start").alias("window_start"),
            F.col("w.end").alias("window_end"),
            "trips",
            "avg_miles",
            (F.col("trips") >= busy_trips).alias("busy"),
        )
    )
