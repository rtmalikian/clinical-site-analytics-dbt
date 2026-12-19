select
    study_id,
    protocol_number,
    title,
    phase,
    therapeutic_area,
    sponsor_type
from {{ ref('studies') }}
