select
    extraction_id,
    site_id,
    study_id,
    field_name,
    extracted_value,
    source_snippet_id,
    cast(grounded as boolean) as grounded,
    cast(confidence as double) as confidence,
    extractor_version
from {{ ref('ai_extractions') }}
