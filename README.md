# Taxi demand alerts

Which New York taxi zones are busy right now? This project plays back real taxi trips as a live stream, counts the pickups in each zone, and sends an alert when a zone gets busy.

![The dashboard: a map of New York coloured by pickups, a list of the busy zones, and one zone over time](docs/dashboard.png)

Built with Kafka, Spark Structured Streaming, Cassandra, Streamlit and Docker. One command starts all of it.

## How it works

```mermaid
flowchart LR
    csv[Recorded trips] --> replay[Replay]
    replay --> trips([Kafka: trips])
    trips --> spark[Spark counts pickups per zone]
    spark --> cassandra[(Cassandra)]
    spark --> alerts([Kafka: alerts])
    spark --> bad([Kafka: bad-trips])
    cassandra --> dashboard[Dashboard]
```

1. The replay sends 8,600 real trips to Kafka, 60 times faster than they happened.
2. Spark counts the pickups per zone in 10-minute windows, with a new window every 5 minutes.
3. Each count goes to Cassandra. A zone with 30 or more pickups also gets one alert.
4. The dashboard reads Cassandra every 3 seconds.

## Run it

You need Docker with about 4 GB of memory.

```
docker compose up --build
```

The first start takes a few minutes. Then open http://localhost:8501 and watch two hours of 10 January 2023 in about two minutes.

To start again from zero, run `docker compose down -v` first. Without it, the same trips are sent again and ignored, so you see nothing new.

## What happens when something goes wrong

| Situation | What happens |
| --- | --- |
| The same trip arrives twice | It is counted once |
| A trip arrives more than 10 minutes late | It may be dropped, and the drop is counted in the log |
| A message cannot be used | It goes to `bad-trips` with the original text and the reason |
| Cassandra is down | Spark keeps trying for 5 minutes, then stops. The batch runs again on the next start |
| The job crashes right after sending an alert | The alert can be sent twice, but is not lost |

I tested this by stopping Cassandra in the middle of a replay, and by sending repeated, late and broken trips. On the sample, all 1,730 counts match a separate calculation made directly from the file.

## Why it is built this way

- **Counts by pickup time, not arrival time.** A delayed trip still lands in the right window.
- **Two tables with the same counts.** Cassandra is fast when a table is sorted for the question. One is sorted by zone, for the history of a zone. The other is sorted by time, for the map.
- **Repeats are harmless.** After a failure, Spark runs the batch again. Writing the same count twice replaces the row, so the result stays correct.
- **Spark 4.0.2, not 4.1.** In my tests, 4.1.1 crashed on the restart after a failed batch ([SPARK-57438](https://issues.apache.org/jira/browse/SPARK-57438)).

## Limits

- It runs on one computer, with one Kafka broker and one Cassandra node. A real service would need several of each.
- "Busy" is the same number for every zone. The next step is to compare each zone with its own usual level.
- It has not been tested under heavy load yet.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest
```

The tests need Java 17 or newer.

## Where things are

- `replay/` sends the recorded trips to Kafka
- `detector/` is the Spark job: `demand.py` holds the rules, `sink.py` the writes, and `job.py` connects them
- `dashboard/` shows the live map
- `schema/tables.cql` creates the Cassandra tables
- `sample/` holds the trips, and the script that makes them
- `compose.yaml` starts everything and holds the settings

Trips and zone map: [NYC Taxi and Limousine Commission, TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

The idea grew out of a big data course.
