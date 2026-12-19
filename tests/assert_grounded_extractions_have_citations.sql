-- Every grounded extraction must cite a source snippet.
select *
from {{ ref('stg_ai_extractions') }}
where grounded = true and (source_snippet_id is null or trim(source_snippet_id) = '')
