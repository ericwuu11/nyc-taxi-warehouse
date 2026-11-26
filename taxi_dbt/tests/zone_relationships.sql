select t.trip_key
from {{ ref('fct_trips') }} t
left join {{ ref('dim_zones') }} p on t.pickup_zone_key = p.zone_id
left join {{ ref('dim_zones') }} d on t.dropoff_zone_key = d.zone_id
where (t.pickup_zone_key <> -1 and p.zone_id is null)
   or (t.dropoff_zone_key <> -1 and d.zone_id is null)
