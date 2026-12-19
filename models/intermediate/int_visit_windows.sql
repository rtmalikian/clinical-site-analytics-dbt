select
    visit_id,
    site_id,
    study_id,
    participant_ref,
    visit_type,
    scheduled_date,
    actual_date,
    visit_status,
    window_days,
    case
        when actual_date is null then null
        else abs(date_diff('day', scheduled_date, actual_date))
    end as deviation_days,
    case
        when actual_date is null then 'No Visit'
        when abs(date_diff('day', scheduled_date, actual_date)) <= window_days then 'In Window'
        else 'Out of Window'
    end as window_compliance
from {{ ref('stg_visits') }}
