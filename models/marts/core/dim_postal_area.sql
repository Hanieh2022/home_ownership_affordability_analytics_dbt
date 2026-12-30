select
    postal_code,
    area_name,
    municipality
from {{ ref('int_postal_areas') }}
