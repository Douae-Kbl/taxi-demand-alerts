# Taxi demand alerts

Which New York taxi zones are busy right now? This project replays taxi trips as a live stream, counts pickups per zone and sends an alert when a zone gets busy.

**Status:** in progress.

```
trips.csv -> replay -> Kafka "trips" -> Spark -> Cassandra (counts per zone)
                                          |     '-> dashboard (map, busy list, history)
                                          |---> Kafka "alerts"    (busy zones)
                                          '---> Kafka "bad-trips" (rejected, with the reason)
```

## Run it

You need Docker with about 4 GB of memory.

```
docker compose up --build
```

The first start takes a few minutes. Then open http://localhost:8501 and watch the morning of 10 January 2023 in about two minutes.

To start again from zero, run `docker compose down -v` first. Without it, the same trips are sent again and ignored, so you see no new alerts.

## How it behaves

| Situation | What happens |
| --- | --- |
| A zone has 30 or more pickups in 10 minutes | One alert for that zone and window |
| A trip arrives more than 10 minutes late | It may be dropped, and the drop is counted in the log |
| The same trip arrives twice | It is counted once |
| A message cannot be used | It goes to `bad-trips` with the original text and the reason |
| Cassandra is down | Spark keeps trying for 5 minutes, then stops. The batch runs again on the next start |
| A crash right after sending an alert | That alert can be sent twice, but is never lost |

The settings are in `compose.yaml`.

## Test it

```
pip install -r requirements-dev.txt
python -m pytest
```

The tests need Java 17 or newer.

## Where things are

- `replay/` sends recorded trips to Kafka at 60 times real speed
- `detector/demand.py` holds the rules, `sink.py` the writes, and `job.py` connects them
- `dashboard/` shows the live map
- `schema/tables.cql` creates the Cassandra tables
- `sample/` holds 8,600 real trips from the morning of 10 January 2023, and the script that makes them

Trips and zone map: [NYC Taxi and Limousine Commission, TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

The idea grew out of a big data course.
