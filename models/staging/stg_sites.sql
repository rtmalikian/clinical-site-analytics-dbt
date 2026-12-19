select
    site_id,
    trim(site_name) as site_name,
    country,
    region,
    site_type,
    principal_investigator
from {{ ref('sites') }}
