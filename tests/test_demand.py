import json

import pytest
from pyspark.sql import SparkSession

from demand import bad_trips, check_trips, good_trips

GOOD = {"trip_id": "t1", "pickup_at": "2023-01-10T07:00:00", "zone_id": 43, "miles": 1.5}


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    )
    yield session
    session.stop()


def check(spark, *values):
    return check_trips(spark.createDataFrame([(v,) for v in values], "value STRING"))


def test_good_trip_passes(spark):
    checked = check(spark, json.dumps(GOOD))
    assert [row.trip_id for row in good_trips(checked).collect()] == ["t1"]
    assert bad_trips(checked).count() == 0


@pytest.mark.parametrize(
    "message, reason",
    [
        ("not json", "no trip_id, or not readable as JSON"),
        (json.dumps(GOOD | {"trip_id": None}), "no trip_id, or not readable as JSON"),
        (json.dumps(GOOD | {"pickup_at": "yesterday"}), "pickup_at missing or not a time"),
        (json.dumps(GOOD | {"zone_id": "oops"}), "zone_id missing or not a number"),
        (json.dumps(GOOD | {"miles": None}), "miles missing or not a number"),
        (json.dumps(GOOD | {"miles": -1}), "miles is negative"),
    ],
)
def test_bad_trip_is_kept_with_its_reason(spark, message, reason):
    checked = check(spark, message)
    assert good_trips(checked).count() == 0
    [row] = bad_trips(checked).collect()
    assert json.loads(row.value) == {"problem": reason, "raw": message}
