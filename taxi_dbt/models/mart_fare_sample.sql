-- Bound the sample within each dashboard filter stratum.
select
    trip_key, pickup_date, pickup_borough, payment_type, distance_miles, fare_amount
from {{ ref('fct_trips') }}
where is_eligible
qualify row_number() over (
    partition by pickup_date, pickup_borough, payment_type
    order by trip_key
) <= 30
