"""Live dashboard: where taxis are in demand right now."""

import json
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from queries import Demand, fill_gaps

BUSY_TRIPS = int(os.environ["BUSY_TRIPS"])
BLUES = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
# Yellow taxis rarely start here, and leaving them out makes Manhattan larger.
NOT_ON_MAP = ["Staten Island", "EWR"]
NO_TRIPS, INK, MUTED, GRID = "#efefef", "#191919", "#666666", "#e7e7e7"


@st.cache_resource
def demand():
    return Demand(os.environ["CASSANDRA_HOST"])


@st.cache_data
def zone_shapes():
    return json.loads(Path(__file__).with_name("zones.json").read_text(encoding="utf-8"))


@st.cache_data
def zone_names():
    return pd.DataFrame([f["properties"] for f in zone_shapes()["features"]])


def zone_map(zones):
    """zones: one row per zone with zone_id, zone, borough, trips and busy."""
    values = zones.set_index("zone_id")[["trips", "busy"]].to_dict("index")
    features = [
        {**f, "properties": {**f["properties"], **values[f["properties"]["zone_id"]]}}
        for f in zone_shapes()["features"]
        if f["properties"]["borough"] not in NOT_ON_MAP
    ]
    shapes = alt.Chart(alt.Data(values=features)).project("mercator")
    tooltip = [
        alt.Tooltip("properties.zone:N", title="Zone"),
        alt.Tooltip("properties.borough:N", title="Borough"),
        alt.Tooltip("properties.trips:Q", title="Pickups"),
    ]
    fill = alt.condition(
        "datum.properties.trips > 0",
        alt.Color(
            "properties.trips:Q",
            title="Pickups in 10 minutes",
            # A fixed scale, so a colour means the same number all the time.
            scale=alt.Scale(domain=[0, 2 * BUSY_TRIPS], range=BLUES, clamp=True),
            legend=alt.Legend(orient="top", gradientLength=220, tickCount=4),
        ),
        alt.value(NO_TRIPS),
    )
    every = shapes.mark_geoshape(stroke="white", strokeWidth=0.5).encode(
        color=fill, tooltip=tooltip
    )
    busy = (
        shapes.mark_geoshape(filled=False, stroke=INK, strokeWidth=1.8)
        .transform_filter("datum.properties.busy")
        .encode(tooltip=tooltip)
    )
    return (every + busy).properties(height=560).configure_view(stroke=None)


def history_chart(history):
    x = alt.X("window_end:T", title=None, axis=alt.Axis(format="%H:%M", grid=False, tickCount=8))
    y = alt.Y(
        "trips:Q",
        title="Pickups in 10 minutes",
        scale=alt.Scale(domainMin=0, domainMax=max(BUSY_TRIPS * 1.2, history.trips.max() * 1.1)),
        axis=alt.Axis(tickMinStep=1, tickCount=5),
    )
    tooltip = [
        alt.Tooltip("window_start:T", title="From", format="%H:%M"),
        alt.Tooltip("window_end:T", title="To", format="%H:%M"),
        alt.Tooltip("trips:Q", title="Pickups"),
    ]
    base = alt.Chart(history).encode(x=x, y=y)
    line = base.mark_line(color=BLUES[2], strokeWidth=2)
    points = base.mark_circle(color=BLUES[2], opacity=1, size=70, stroke="white", strokeWidth=2).encode(
        tooltip=tooltip
    )
    limit = alt.Chart(pd.DataFrame({"trips": [BUSY_TRIPS], "text": [f"Busy from {BUSY_TRIPS}"]}))
    rule = limit.mark_rule(color=MUTED, strokeWidth=1.5, strokeDash=[6, 4]).encode(y="trips:Q")
    label = limit.mark_text(color=MUTED, align="right", dy=12).encode(
        x=alt.value("width"), y="trips:Q", text="text:N"
    )
    return (
        (rule + label + line + points)
        .properties(height=240)
        .configure_view(stroke=None)
        .configure_axis(gridColor=GRID, labelColor=MUTED, titleColor=MUTED, domainColor=GRID)
    )


@st.fragment(run_every=3)
def live():
    now = demand().current_window()
    if now.empty:
        st.info("Waiting for the first trips. This can take a minute after starting.")
        return

    start, end = now.window_start[0], now.window_end[0]
    zones = zone_names().merge(now[["zone_id", "trips", "busy"]], on="zone_id", how="left")
    zones["trips"] = zones.trips.fillna(0).astype(int)
    zones["busy"] = zones.busy.eq(True)
    busy = zones[zones.busy].sort_values("trips", ascending=False)

    st.caption(f"Pickups on {start:%A} {start.day} {start:%B %Y}, {start:%H:%M} to {end:%H:%M}")
    left, right = st.columns([3, 2], gap="large")

    with left:
        st.altair_chart(zone_map(zones), width="stretch")
        st.caption(
            "Dark outline: busy zone. Grey: no pickups."
            " Staten Island and Newark Airport are left out of the map."
        )

    with right:
        st.subheader(f"{len(busy)} busy zones" if len(busy) != 1 else "1 busy zone")
        if busy.empty:
            st.write(f"No zone has {BUSY_TRIPS} pickups yet.")
        else:
            st.dataframe(
                busy[["zone", "borough", "trips"]],
                hide_index=True,
                height=min(250, 38 + 35 * len(busy)),
                column_config={"zone": "Zone", "borough": "Borough", "trips": "Pickups"},
            )

        st.subheader("One zone over time")
        names = zones.sort_values("zone").set_index("zone_id")
        ids = names.index.tolist()
        busiest = int(zones.loc[zones.trips.idxmax(), "zone_id"])
        zone_id = st.selectbox(
            "Zone",
            ids,
            index=ids.index(busiest),
            format_func=lambda i: f"{names.zone[i]}, {names.borough[i]}",
            key="zone",
        )
        history = fill_gaps(demand().zone_history(zone_id, start), start)
        st.altair_chart(history_chart(history), width="stretch")
        st.caption("While trips come in, the last point is still going up.")


st.set_page_config(page_title="Taxi demand", layout="wide")
st.title("Where are taxis busy right now?")
live()
