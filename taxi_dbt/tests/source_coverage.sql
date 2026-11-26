with expected_months as (
    select to_date(regexp_substr(source_file, '[0-9]{4}-[0-9]{2}') || '-01') as pickup_month
    from {{ source('taxi_raw', 'file_log') }}
    where endswith(source_file, '.parquet')
)
select coalesce(e.pickup_month, a.pickup_month) as pickup_month
from expected_months e full outer join {{ ref('mart_source_audit') }} a using (pickup_month)
where e.pickup_month is null or a.api_trips is null or a.parquet_trips is null
