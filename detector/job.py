"""Reads trips from Kafka and keeps the demand per zone up to date."""

import os

from pyspark.sql import SparkSession
from pyspark.sql.streaming import StreamingQueryListener

from demand import bad_trips, check_trips, good_trips, zone_demand
from sink import Sink


class LateCounter(StreamingQueryListener):
    """Prints how many trips were dropped for arriving too late.

    The step that removes repeats sees every trip first, so its count is exact.
    """

    def __init__(self):
        self.total = 0

    def onQueryStarted(self, event):
        pass

    def onQueryProgress(self, event):
        late = sum(
            op.numRowsDroppedByWatermark
            for op in event.progress.stateOperators
            if op.operatorName == "dedupeWithinWatermark"
        )
        if late:
            self.total += late
            print(f"too late: {late} trips dropped, {self.total} in total", flush=True)

    def onQueryIdle(self, event):
        pass

    def onQueryTerminated(self, event):
        pass


def main():
    env = os.environ
    spark = (
        SparkSession.builder.appName("taxi-demand")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    spark.streams.addListener(LateCounter())

    messages = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", env["KAFKA_BOOTSTRAP"])
        .option("subscribe", "trips")
        .option("startingOffsets", "earliest")
        .load()
    )
    checked = check_trips(messages)

    demand = zone_demand(
        good_trips(checked),
        window=env["WINDOW"],
        slide=env["SLIDE"],
        allowed_lateness=env["ALLOWED_LATENESS"],
        busy_trips=int(env["BUSY_TRIPS"]),
    )
    sink = Sink(env["CASSANDRA_HOST"], env["KAFKA_BOOTSTRAP"], float(env["RETRY_SECONDS"]))
    (
        demand.writeStream.queryName("demand")
        .outputMode("update")
        .option("checkpointLocation", "/checkpoints/zone_demand")
        .trigger(processingTime="5 seconds")
        .foreachBatch(sink.write)
        .start()
    )
    (
        bad_trips(checked)
        .writeStream.queryName("bad-trips")
        .format("kafka")
        .option("kafka.bootstrap.servers", env["KAFKA_BOOTSTRAP"])
        .option("topic", "bad-trips")
        .option("checkpointLocation", "/checkpoints/bad_trips")
        .trigger(processingTime="5 seconds")
        .start()
    )
    # If either part fails, stop everything instead of running half a job.
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
