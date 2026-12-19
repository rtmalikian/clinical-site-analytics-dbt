select
    s.site_id,
    s.site_name,
    s.country,
    s.region,
    s.site_type,
    s.principal_investigator,
    count(distinct v.study_id) as studies_active,
    count(v.visit_id) as total_visits
from {{ ref('stg_sites') }} s
left join {{ ref('stg_visits') }} v on v.site_id = s.site_id
group by 1, 2, 3, 4, 5, 6
