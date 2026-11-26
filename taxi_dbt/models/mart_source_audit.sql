with parquet_counts as (
    select source_month as pickup_month,
           count(*) as parquet_trips,
           count_if(is_eligible) as eligible_trips
    from {{ ref('stg_taxi_trips') }}
    where date_trunc('month', pickup_at::date) = source_month
    group by 1
), api_counts as (
    select payload:"metric_month"::varchar::date as pickup_month,
           sum(payload:"trip_count"::varchar::number) as api_trips
    from {{ source('taxi_raw', 'api_pickups') }}
    group by 1
)
select
    coalesce(p.pickup_month, a.pickup_month) as pickup_month,
    p.parquet_trips,
    a.api_trips,
    p.parquet_trips - a.api_trips as source_difference,
    coalesce(p.eligible_trips, 0) as eligible_trips
from parquet_counts p
full outer join api_counts a using (pickup_month)
