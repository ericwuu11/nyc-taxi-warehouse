with staged_counts as (
    select source_file, count(*) as trip_count
    from {{ ref('stg_taxi_trips') }}
    group by 1
), logged_counts as (
    select source_file, sum(row_count) as trip_count
    from {{ source('taxi_raw', 'file_log') }}
    where endswith(source_file, '.parquet')
    group by 1
)
select *
from staged_counts s full outer join logged_counts l using (source_file)
where s.trip_count is distinct from l.trip_count
