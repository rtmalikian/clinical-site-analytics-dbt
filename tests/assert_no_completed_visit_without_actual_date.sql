-- Completed visits must have an actual date.
select *
from {{ ref('stg_visits') }}
where visit_status = 'Completed' and actual_date is null
