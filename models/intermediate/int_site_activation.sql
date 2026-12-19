with activations as (
    select
        site_id,
        study_id,
        max(case when field_name = 'site_status' then extracted_value end) as site_status,
        max(case when field_name = 'activation_date' then cast(extracted_value as date) end) as activation_date,
        count(*) as grounded_extraction_count,
        avg(confidence) as avg_extraction_confidence
    from {{ ref('stg_ai_extractions') }}
    where grounded = true
    group by site_id, study_id
)
select * from activations
