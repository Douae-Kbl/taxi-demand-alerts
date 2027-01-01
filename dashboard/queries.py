"""Reads the counts from Cassandra for the dashboard."""

import pandas as pd
from cassandra.cluster import Cluster

HISTORY_WINDOWS = 24  # two hours, one window every 5 minutes


class Demand:
    def __init__(self, cassandra_host):
        self.session = Cluster([cassandra_host]).connect("taxi")
        prepare = self.session.prepare
        self.days = prepare("SELECT DISTINCT day FROM demand_by_window")
        self.newest = prepare(
            "SELECT window_start FROM demand_by_window WHERE day = ?"
            " PER PARTITION LIMIT 1"
        )
        self.before = prepare(
            "SELECT window_start FROM demand_by_window WHERE day = ? AND window_start < ? LIMIT 1"
        )
        self.window = prepare(
            "SELECT zone_id, window_start, window_end, trips, avg_miles, busy"
            " FROM demand_by_window WHERE day = ? AND window_start = ?"
        )
        self.history = prepare(
            "SELECT window_start, window_end, trips FROM zone_demand"
            " WHERE zone_id = ? AND window_start <= ? LIMIT ?"
        )

    def current_window(self):
        """Every zone in the window to show, or an empty table before any data.

        Windows overlap, so the newest one has only just begun. The one before
        it covers the last 5 to 10 minutes, which says more.
        """
        days = [row.day for row in self.session.execute(self.days)]
        if not days:
            return pd.DataFrame()
        day = max(days)
        start = self.session.execute(self.newest, [day]).one().window_start
        earlier = self.session.execute(self.before, [day, start]).one()
        if earlier:
            start = earlier.window_start
        return pd.DataFrame(self.session.execute(self.window, [day, start]).all())

    def zone_history(self, zone_id, until):
        rows = self.session.execute(self.history, [zone_id, until, HISTORY_WINDOWS]).all()
        return pd.DataFrame(rows, columns=["window_start", "window_end", "trips"])


def fill_gaps(history, until):
    """A zone has no row for a window without trips, so add those as zero."""
    starts = pd.date_range(end=until, periods=HISTORY_WINDOWS, freq="5min")
    if len(history):
        starts = starts[starts >= history.window_start.min()]
    filled = history.set_index("window_start").reindex(starts).rename_axis("window_start")
    filled["trips"] = filled.trips.fillna(0).astype(int)
    filled = filled.reset_index()
    filled["window_end"] = filled.window_start + pd.Timedelta(minutes=10)
    return filled
