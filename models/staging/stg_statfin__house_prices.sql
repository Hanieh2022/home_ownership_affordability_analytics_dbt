with source as (
    select * from {{ source('raw', 'house_prices') }}
)

select
    postal_code,
    {{ postal_area_name('postal_area') }} as area_name,
    {{ postal_area_municipality('postal_area') }} as municipality,
    building_type as building_type_code,
    building_type_name as building_type,
    cast(year as integer) as year,
    max(case when measure = 'keskihinta_aritm_nw' then value end) as price_per_m2,
    cast(max(case when measure = 'lkm_julk20' then value end) as integer) as sales_count,
    max(loaded_at) as loaded_at
from source
group by
    postal_code,
    postal_area,
    building_type,
    building_type_name,
    year
