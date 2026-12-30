-- Postal areas in the Helsinki metropolitan area. Names come from the income data,
-- which uses newer postal code boundaries, with house prices as a fallback.
with labels as (
    select postal_code, area_name, municipality, 1 as priority
    from {{ ref('stg_statfin__household_income') }}

    union all

    select postal_code, area_name, municipality, 2 as priority
    from {{ ref('stg_statfin__house_prices') }}
)

select
    postal_code,
    area_name,
    municipality
from labels
where municipality in (
    {%- for municipality in var('metro_municipalities') %}
    '{{ municipality }}'{{ "," if not loop.last }}
    {%- endfor %}
)
qualify row_number() over (
    partition by postal_code
    order by priority, area_name
) = 1
