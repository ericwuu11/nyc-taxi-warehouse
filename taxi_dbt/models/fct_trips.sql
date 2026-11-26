select
    t.*,
    t.pickup_at::date as pickup_date,
    hour(t.pickup_at) as pickup_hour,
    dayofweekiso(t.pickup_at) as pickup_weekday,
    coalesce(p.zone_id, -1) as pickup_zone_key,
    coalesce(p.borough, 'Unknown') as pickup_borough,
    coalesce(p.zone_name, 'Unknown') as pickup_zone,
    coalesce(d.zone_id, -1) as dropoff_zone_key,
    coalesce(d.borough, 'Unknown') as dropoff_borough,
    coalesce(d.zone_name, 'Unknown') as dropoff_zone,
    datediff('second', t.pickup_at, t.dropoff_at) / 60.0 as duration_minutes,
    iff(t.distance_miles > 0, t.fare_amount / nullif(t.distance_miles, 0), null) as fare_per_mile
from {{ ref('stg_taxi_trips') }} t
left join {{ ref('dim_zones') }} p on t.pickup_zone_id = p.zone_id
left join {{ ref('dim_zones') }} d on t.dropoff_zone_id = d.zone_id
