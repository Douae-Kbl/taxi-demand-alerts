CREATE KEYSPACE IF NOT EXISTS taxi
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- The same counts are kept in two tables, because Cassandra reads fastest when a
-- table is sorted for the question. Writing the same window again replaces the
-- row, so a repeated Spark batch does not create duplicates.

-- Question: how did one zone do over time?
CREATE TABLE IF NOT EXISTS taxi.zone_demand (
    zone_id      int,
    window_start timestamp,
    window_end   timestamp,
    trips        bigint,
    avg_miles    double,
    busy         boolean,
    PRIMARY KEY (zone_id, window_start)
) WITH CLUSTERING ORDER BY (window_start DESC);

-- Question: how is every zone doing in one time window?
CREATE TABLE IF NOT EXISTS taxi.demand_by_window (
    day          date,
    window_start timestamp,
    zone_id      int,
    window_end   timestamp,
    trips        bigint,
    avg_miles    double,
    busy         boolean,
    PRIMARY KEY (day, window_start, zone_id)
) WITH CLUSTERING ORDER BY (window_start DESC, zone_id ASC);

-- Remembers which busy windows were already announced, so each is sent once.
CREATE TABLE IF NOT EXISTS taxi.alerts_sent (
    zone_id      int,
    window_start timestamp,
    PRIMARY KEY (zone_id, window_start)
);
