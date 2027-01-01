CREATE KEYSPACE IF NOT EXISTS taxi
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- One row per zone and time window. Writing the same window again replaces the
-- row, so a repeated Spark batch does not create duplicates.
CREATE TABLE IF NOT EXISTS taxi.zone_demand (
    zone_id      int,
    window_start timestamp,
    window_end   timestamp,
    trips        bigint,
    avg_miles    double,
    busy         boolean,
    PRIMARY KEY (zone_id, window_start)
) WITH CLUSTERING ORDER BY (window_start DESC);

-- Remembers which busy windows were already announced, so each is sent once.
CREATE TABLE IF NOT EXISTS taxi.alerts_sent (
    zone_id      int,
    window_start timestamp,
    PRIMARY KEY (zone_id, window_start)
);
