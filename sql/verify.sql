-- Run in the project database after a successful publication.
select source_file, row_count, loaded_at
from taxi_raw.file_log order by source_file;

select count(*) as modeled_trips,
       sum(iff(is_eligible, 1, 0)) as eligible_trips,
       sum(iff(is_eligible, 0, 1)) as excluded_trips
from taxi_published.fct_trips;

-- Dashboard default KPIs. Match the app's date and filters when comparing.
select sum(trip_count) as dashboard_trips,
       sum(total_fare) / nullif(sum(trip_count), 0) as average_base_fare,
       sum(total_duration_minutes) / nullif(sum(trip_count), 0) as average_minutes
from taxi_published.mart_trips_daily;

select count(*) as compared_months,
       sum(parquet_trips) as parquet_trips,
       sum(api_trips) as api_trips,
       sum(iff(source_difference <> 0, 1, 0)) as months_with_different_counts
from taxi_published.mart_source_audit
where parquet_trips is not null and api_trips is not null;

-- Rank pickup zones for the full published snapshot.
select pickup_zone, pickup_borough, sum(trip_count) as trips
from taxi_published.mart_zone_hourly
group by 1, 2 order by trips desc limit 10;

-- Compare selected hours with weekday and weekend totals normalized per day.
select iff(pickup_weekday <= 5, 'Weekday', 'Weekend') as day_type,
       pickup_hour, sum(trip_count) as trips,
       round(sum(trip_count) / count(distinct pickup_date)) as trips_per_day
from taxi_published.mart_zone_hourly
where pickup_hour in (0, 8, 9, 17, 18, 19)
group by 1, 2 order by 1, 2;

-- Fare quartiles for three distance bands. A band starting at one mile
-- includes distances from 1.00 miles up to, but excluding, 2.00 miles.
select floor(distance_miles) as miles_from,
       count(*) as trips,
       round(avg(fare_amount), 2) as mean_base_fare,
       percentile_cont(0.25) within group (order by fare_amount) as fare_p25,
       percentile_cont(0.75) within group (order by fare_amount) as fare_p75
from taxi_published.fct_trips
where is_eligible and floor(distance_miles) in (1, 2, 5)
group by 1 order by 1;
