-- Activation date must not be after the first completed visit for that site/study.
with first_visits as (
    select site_id, study_id, min(actual_date) as first_visit_date
    from {{ ref('stg_visits') }}
    where actual_date is not null
    group by site_id, study_id
)
select a.site_id, a.study_id, a.activation_date, f.first_visit_date
from {{ ref('int_site_activation') }} a
join first_visits f on f.site_id = a.site_id and f.study_id = a.study_id
where a.activation_date is not null and a.activation_date > f.first_visit_date
