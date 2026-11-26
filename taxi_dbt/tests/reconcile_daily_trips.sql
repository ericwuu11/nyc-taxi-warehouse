with expected as (
    select pickup_date, pickup_borough, payment_type, count(*) as trips, sum(fare_amount) as fare
    from {{ ref('fct_trips') }}
    where is_eligible
    group by 1, 2, 3
)
select *
from expected e full outer join {{ ref('mart_trips_daily') }} d
    using (pickup_date, pickup_borough, payment_type)
where e.trips is distinct from d.trip_count or e.fare is distinct from d.total_fare
