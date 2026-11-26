"""Streamlit dashboard backed by the last tested Snowflake publication."""
from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st
from snowflake.connector.errors import Error

from connection import connect

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

st.set_page_config(page_title="NYC Yellow Taxi | Q1 2025", page_icon="🚕", layout="wide")
st.title("NYC Yellow Taxi")
st.caption("Pickup demand and base fares · January–March 2025 · NYC Taxi & Limousine Commission")


@st.cache_data(ttl=300, show_spinner=False)
def filter_options():
    with connect("TAXI_PUBLISHED") as connection, connection.cursor() as cursor:
        return query(cursor, "select distinct pickup_date, pickup_borough, payment_type from mart_trips_daily")


def query(cursor, sql, params=()):
    cursor.execute(sql, params)
    return pd.DataFrame(cursor.fetchall(), columns=[c.name.lower() for c in cursor.description])


def predicate(start, end, borough, payment):
    clauses = ["pickup_date >= %s", "pickup_date <= %s"]
    params = [start, end]
    for column, value in (("pickup_borough", borough), ("payment_type", payment)):
        if value != "All":
            clauses.append(f"{column} = %s")
            params.append(value)
    return " and ".join(clauses), tuple(params)


try:
    options = filter_options()
except (Error, KeyError):
    st.error("The published Snowflake tables are unavailable. Check your connection and run the pipeline.")
    st.stop()

if options.empty:
    st.info("The published tables contain no eligible trips.")
    st.stop()

first = pd.Timestamp(options.pickup_date.min()).date()
last = pd.Timestamp(options.pickup_date.max()).date()
date_col, borough_col, payment_col = st.columns([2, 1, 1])
period = date_col.date_input("Pickup dates", (first, last), min_value=first, max_value=last)
borough = borough_col.selectbox("Pickup borough", ["All", *sorted(options.pickup_borough.unique())])
payment = payment_col.selectbox("Payment type", ["All", *sorted(options.payment_type.unique())])

if len(period) != 2:
    st.info("Select an end date.")
    st.stop()

@st.cache_data(ttl=300, show_spinner="Querying Snowflake…")
def dashboard_data(start, end, borough, payment):
    where, params = predicate(start, end, borough, payment)
    with connect("TAXI_PUBLISHED") as connection, connection.cursor() as cursor:
        daily = query(
            cursor,
            f"""
            select pickup_date, sum(trip_count) as trips, sum(total_fare) as fare,
                   sum(total_duration_minutes) as duration
            from mart_trips_daily where {where} group by 1 order by 1
            """,
            params,
        )
        hourly = query(
            cursor,
            f"""
            select pickup_hour, pickup_weekday, sum(trip_count) as trips
            from mart_zone_hourly where {where} group by 1, 2
            """,
            params,
        )
        zones = query(
            cursor,
            f"""
            select pickup_zone || ' (' || pickup_borough || ')' as zone, sum(trip_count) as trips
            from mart_zone_hourly where {where}
            group by 1 order by trips desc, zone limit 10
            """,
            params,
        )
        boroughs = query(
            cursor,
            f"""
            select pickup_borough as borough, sum(trip_count) as trips,
                   sum(total_fare) / sum(trip_count) as mean_fare,
                   sum(total_duration_minutes) / sum(trip_count) as mean_minutes
            from mart_trips_daily where {where} group by 1 order by trips desc
            """,
            params,
        )
        sample = query(
            cursor,
            f"""
            select distance_miles, fare_amount, pickup_borough
            from mart_fare_sample where {where} order by trip_key limit 3000
            """,
            params,
        )
        audit = query(
            cursor,
            """
            select pickup_month, parquet_trips, api_trips, source_difference, eligible_trips
            from mart_source_audit where pickup_month between date_trunc('month', to_date(%s))
                and date_trunc('month', to_date(%s)) order by pickup_month
            """,
            (start, end),
        )
    return daily, hourly, zones, boroughs, sample, audit


try:
    daily, hourly, zones, boroughs, sample, audit = dashboard_data(*period, borough, payment)
except Error:
    st.error("Snowflake could not return the dashboard data. Check the connection and query history.")
    st.stop()

if daily.empty:
    st.info("No eligible trips match these filters.")
    st.stop()

total = int(daily.trips.sum())
a, b, c = st.columns(3)
a.metric("Trips", f"{total:,}")
b.metric("Average base fare", f"${float(daily.fare.sum()) / total:,.2f}")
c.metric("Average duration", f"{float(daily.duration.sum()) / total:,.1f} min")

left, right = st.columns([3, 2])
with left:
    st.subheader("Pickups by weekday and hour")
    # Normalize by the number of selected occurrences of each weekday.
    day_count = {day: 0 for day in range(1, 8)}
    current = period[0]
    while current <= period[1]:
        day_count[current.isoweekday()] += 1
        current += timedelta(days=1)
    hours = pd.MultiIndex.from_product(
        [range(24), [day for day in day_count if day_count[day]]],
        names=["pickup_hour", "pickup_weekday"],
    )
    hourly = hourly.set_index(["pickup_hour", "pickup_weekday"]).reindex(hours, fill_value=0).reset_index()
    hourly["weekday"] = hourly.pickup_weekday.map(dict(enumerate(WEEKDAYS, 1)))
    hourly["mean_trips"] = hourly.trips.astype(float) / hourly.pickup_weekday.map(day_count)
    st.altair_chart(
        alt.Chart(hourly).mark_rect().encode(
            x=alt.X("pickup_hour:O", title="Local pickup hour"),
            y=alt.Y("weekday:N", sort=WEEKDAYS, title=None),
            color=alt.Color("mean_trips:Q", title="Trips per day", scale=alt.Scale(scheme="tealblues")),
            tooltip=[
                "weekday:N", "pickup_hour:O",
                alt.Tooltip("trips:Q", title="Total trips", format=","),
                alt.Tooltip("mean_trips:Q", title="Trips per day", format=",.1f"),
            ],
        ).properties(height=240),
        width="stretch",
    )

with right:
    st.subheader("Top 10 pickup zones")
    st.altair_chart(
        alt.Chart(zones).mark_bar(color="#087f8c").encode(
            x=alt.X("trips:Q", title="Trips"),
            y=alt.Y("zone:N", sort="-x", title=None, axis=alt.Axis(labelLimit=210)),
            tooltip=["zone:N", alt.Tooltip("trips:Q", format=",")],
        ).properties(height=240),
        width="stretch",
    )

st.subheader("Daily trips")
calendar = pd.DataFrame({"pickup_date": pd.date_range(*period)})
daily["pickup_date"] = pd.to_datetime(daily.pickup_date)
daily = calendar.merge(daily, on="pickup_date", how="left").fillna({"trips": 0})
st.altair_chart(
    alt.Chart(daily).mark_line(point=True, color="#087f8c").encode(
        x=alt.X("pickup_date:T", title="Pickup date"),
        y=alt.Y("trips:Q", title="Trips"),
        tooltip=[alt.Tooltip("pickup_date:T", format="%b %d"), alt.Tooltip("trips:Q", format=",")],
    ).properties(height=220),
    width="stretch",
)

st.subheader("Distance and base fare")
st.caption("Up to 3,000 sampled trips. The sample is capped by date, borough and payment type before the overall display limit.")
st.altair_chart(
    alt.Chart(sample).mark_circle(size=23, opacity=0.32).encode(
        x=alt.X("distance_miles:Q", title="Trip distance (mi)"),
        y=alt.Y("fare_amount:Q", title="Base fare ($)"),
        color=alt.Color("pickup_borough:N", title="Pickup borough"),
        tooltip=["distance_miles:Q", "fare_amount:Q", "pickup_borough:N"],
    ).interactive().properties(height=270),
    width="stretch",
)

with st.expander("Borough comparison and source checks"):
    st.dataframe(
        boroughs, hide_index=True,
        column_config={
            "borough": "Pickup borough", "trips": "Trips",
            "mean_fare": st.column_config.NumberColumn("Average base fare", format="$%.2f"),
            "mean_minutes": st.column_config.NumberColumn("Average duration (min)", format="%.1f"),
        },
    )
    st.caption("The source check compares all recorded pickups in each selected calendar month, before dashboard eligibility rules.")
    st.dataframe(audit, hide_index=True)

st.caption("Base fare uses TLC fare_amount. The dashboard counts eligible recorded pickups and describes this three-month snapshot.")
