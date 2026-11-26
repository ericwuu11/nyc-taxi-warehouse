select
    pickup_date, pickup_borough, payment_type,
    sum(trip_count) as trip_count,
    sum(total_fare) as total_fare,
    sum(total_duration_minutes) as total_duration_minutes
from {{ ref('mart_zone_hourly') }}
group by all
