select
    site_id,
    site_name,
    count(*) as total_visits,
    sum(case when visit_status = 'Completed' then 1 else 0 end) as completed_visits,
    sum(case when window_compliance = 'In Window' then 1 else 0 end) as in_window_visits,
    sum(case when window_compliance = 'Out of Window' then 1 else 0 end) as out_of_window_visits,
    round(
        100.0 * sum(case when window_compliance = 'In Window' then 1 else 0 end)
        / nullif(sum(case when actual_date is not null then 1 else 0 end), 0), 2
    ) as in_window_pct,
    round(avg(deviation_days), 2) as avg_deviation_days,
    count(distinct participant_ref) as participants_seen
from {{ ref('fct_site_operations') }}
group by site_id, site_name
