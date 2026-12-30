select
    cast(month || '-01' as date) as month_start,
    cast(substr(month, 1, 4) as integer) as year,
    value as mortgage_rate_pct,
    loaded_at
from {{ source('raw', 'mortgage_rates') }}
