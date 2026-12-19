select
    visit_id,
    site_id,
    study_id,
    participant_ref,
    visit_type,
    cast(scheduled_date as date) as scheduled_date,
    cast(actual_date as date) as actual_date,
    visit_status,
    cast(window_days as integer) as window_days
from {{ ref('visits') }}
