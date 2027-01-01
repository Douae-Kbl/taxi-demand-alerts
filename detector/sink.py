"""Writes each batch of results to Cassandra, and new busy zones to the alerts topic."""

import time

from cassandra import DriverException, OperationTimedOut, RequestExecutionException
from cassandra.cluster import Cluster, NoHostAvailable
from cassandra.concurrent import execute_concurrent_with_args
from pyspark.sql import functions as F

CASSANDRA_DOWN = (
    NoHostAvailable,
    OperationTimedOut,
    RequestExecutionException,
    DriverException,
)


def retry(action, for_seconds, wait=1.0, max_wait=15.0):
    """Run action, trying again with growing pauses while Cassandra is down.

    Gives up after for_seconds and raises the last error.
    """
    deadline = time.monotonic() + for_seconds
    while True:
        try:
            return action()
        except CASSANDRA_DOWN as error:
            if time.monotonic() + wait > deadline:
                raise
            print(f"Cassandra not answering, retrying in {wait:.0f}s: {error}", flush=True)
            time.sleep(wait)
            wait = min(wait * 2, max_wait)


class Sink:
    def __init__(self, cassandra_host, kafka_bootstrap, retry_seconds):
        self.session = Cluster([cassandra_host]).connect("taxi")
        self.save_demand = self.session.prepare(
            "INSERT INTO zone_demand (zone_id, window_start, window_end, trips, avg_miles, busy)"
            " VALUES (?, ?, ?, ?, ?, ?)"
        )
        self.save_by_window = self.session.prepare(
            "INSERT INTO demand_by_window"
            " (zone_id, window_start, window_end, trips, avg_miles, busy, day)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)"
        )
        self.find_sent = self.session.prepare(
            "SELECT zone_id FROM alerts_sent WHERE zone_id = ? AND window_start = ?"
        )
        self.save_sent = self.session.prepare(
            "INSERT INTO alerts_sent (zone_id, window_start) VALUES (?, ?)"
        )
        self.kafka_bootstrap = kafka_bootstrap
        self.retry_seconds = retry_seconds

    def write(self, batch, batch_id):
        """Called by Spark for every batch.

        If Cassandra stays down, this raises and the job stops. Spark has not
        marked the batch as done, so it runs again on the next start and no
        result is lost. Writing the same rows twice is harmless.
        """
        rows = batch.collect()
        self._run(self.save_demand, [tuple(row) for row in rows])
        self._run(self.save_by_window, [(*row, row.window_start.date()) for row in rows])

        busy = [row for row in rows if row.busy]
        found = self._run(self.find_sent, [(r.zone_id, r.window_start) for r in busy])
        new = [row for row, hit in zip(busy, found) if hit.one() is None]
        if new:
            self._send_alerts(batch.sparkSession, new)
            # Saved only after sending: a crash in between repeats an alert
            # instead of losing it.
            self._run(self.save_sent, [(r.zone_id, r.window_start) for r in new])

        print(f"batch {batch_id}: {len(rows)} zone windows, {len(new)} new alerts", flush=True)

    def _run(self, statement, all_args):
        def action():
            results = execute_concurrent_with_args(
                self.session, statement, all_args, concurrency=50, raise_on_first_error=True
            )
            return [result for _, result in results]

        return retry(action, self.retry_seconds) if all_args else []

    def _send_alerts(self, spark, rows):
        spark.createDataFrame(rows).select(
            F.col("zone_id").cast("string").alias("key"),
            F.to_json(F.struct("zone_id", "window_start", "window_end", "trips")).alias("value"),
        ).write.format("kafka").option("kafka.bootstrap.servers", self.kafka_bootstrap).option(
            "topic", "alerts"
        ).save()
