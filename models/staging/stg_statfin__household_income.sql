with source as (
    select * from {{ source('raw', 'household_income') }}
)

select
    postal_code,
    {{ postal_area_name('postal_area') }} as area_name,
    {{ postal_area_municipality('postal_area') }} as municipality,
    cast(year as integer) as year,
    cast(max(case when measure = 'tr_kuty' then value end) as integer) as household_count,
    -- Areas without residents are published as 0, which means no data rather than no income.
    nullif(max(case when measure = 'tr_mtu' then value end), 0) as median_income,
    max(loaded_at) as loaded_at
from source
group by
    postal_code,
    postal_area,
    year
