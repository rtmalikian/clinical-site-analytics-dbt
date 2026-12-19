select
    document_id,
    site_id,
    study_id,
    document_type,
    cast(received_date as date) as received_date,
    source_snippet_id
from {{ ref('documents') }}
