select
    w.visit_id,
    w.site_id,
    s.site_name,
    w.study_id,
    st.protocol_number,
    w.participant_ref,
    w.visit_type,
    w.scheduled_date,
    w.actual_date,
    w.visit_status,
    w.deviation_days,
    w.window_compliance,
    a.site_status,
    a.activation_date
from {{ ref('int_visit_windows') }} w
join {{ ref('stg_sites') }} s on s.site_id = w.site_id
join {{ ref('stg_studies') }} st on st.study_id = w.study_id
left join {{ ref('int_site_activation') }} a
  on a.site_id = w.site_id and a.study_id = w.study_id
