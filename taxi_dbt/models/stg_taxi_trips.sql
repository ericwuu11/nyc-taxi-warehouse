with typed as (
    select
        sha2(source_file || ':' || source_row::varchar, 256) as trip_key,
        source_file,
        source_row,
        loaded_at,
        try_to_date(regexp_substr(source_file, '[0-9]{4}-[0-9]{2}') || '-01') as source_month,
        try_to_timestamp_ntz(payload:"tpep_pickup_datetime"::varchar) as pickup_at,
        try_to_timestamp_ntz(payload:"tpep_dropoff_datetime"::varchar) as dropoff_at,
        try_to_number(payload:"PULocationID"::varchar) as pickup_zone_id,
        try_to_number(payload:"DOLocationID"::varchar) as dropoff_zone_id,
        try_to_decimal(payload:"trip_distance"::varchar, 18, 4) as distance_miles,
        try_to_decimal(payload:"fare_amount"::varchar, 18, 2) as fare_amount,
        try_to_number(payload:"payment_type"::varchar) as payment_code
    from {{ source('taxi_raw', 'trips') }}
)
select
    *,
    case payment_code
        when 0 then 'Flex fare'
        when 1 then 'Credit card'
        when 2 then 'Cash'
        when 3 then 'No charge'
        when 4 then 'Dispute'
        when 5 then 'Unknown'
        when 6 then 'Voided trip'
        else 'Unknown'
    end as payment_type,
    coalesce(
        pickup_at is not null
        and dropoff_at >= pickup_at
        and date_trunc('month', pickup_at::date) = source_month
        and pickup_zone_id is not null and dropoff_zone_id is not null
        and distance_miles > 0 and fare_amount >= 0,
        false
    ) as is_eligible
from typed
