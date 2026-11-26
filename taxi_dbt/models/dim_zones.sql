select
    try_to_number(payload:"LocationID"::varchar) as zone_id,
    coalesce(nullif(trim(payload:"Borough"::varchar), ''), 'Unknown') as borough,
    coalesce(nullif(trim(payload:"Zone"::varchar), ''), 'Unknown') as zone_name,
    payload:"service_zone"::varchar as service_zone
from {{ source('taxi_raw', 'zones') }}
