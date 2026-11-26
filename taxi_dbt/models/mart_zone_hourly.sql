select
    pickup_date, pickup_hour, pickup_weekday, pickup_zone_key,
    pickup_borough, pickup_zone, payment_type,
    count(*) as trip_count,
    sum(fare_amount) as total_fare,
    sum(duration_minutes) as total_duration_minutes,
    avg(fare_amount) as avg_fare,
    avg(duration_minutes) as avg_duration_minutes
from {{ ref('fct_trips') }}
where is_eligible
group by all
