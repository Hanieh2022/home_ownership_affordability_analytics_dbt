-- Prices for the region, each municipality and each postal area, by building type and
-- for all types together.
with prices as (
    select
        areas.municipality,
        current_year.postal_code,
        current_year.building_type,
        current_year.year,
        current_year.sales_count,
        current_year.price_per_m2,
        base_year.price_per_m2 as base_price_per_m2,
        case
            when current_year.price_per_m2 is not null
                then current_year.sales_count
        end as priced_sales,
        -- Growth compares only the same area and building type in both years, so a change
        -- in what was sold does not look like a change in price.
        case
            when current_year.price_per_m2 is not null and base_year.price_per_m2 is not null
                then current_year.sales_count + base_year.sales_count
        end as comparable_weight
    from {{ ref('fct_house_prices') }} as current_year
    inner join {{ ref('dim_postal_area') }} as areas
        on current_year.postal_code = areas.postal_code
    left join {{ ref('fct_house_prices') }} as base_year
        on
            current_year.postal_code = base_year.postal_code
            and current_year.building_type_code = base_year.building_type_code
            and base_year.year = {{ var('base_year') }}
)

select
    {{ geography_level() }} as geography_level,
    {{ geography_id() }} as geography_id,
    case when grouping(building_type) = 1 then 'All types' else building_type end as building_type,
    year,
    sum(sales_count) as sales_count,
    round(sum(price_per_m2 * priced_sales) / nullif(sum(priced_sales), 0), 4) as price_per_m2,
    round(
        (
            sum(price_per_m2 * comparable_weight)
            / nullif(sum(base_price_per_m2 * comparable_weight), 0)
            - 1
        ) * 100,
        4
    ) as price_growth_pct
from prices
group by grouping sets (
    (year),
    (year, building_type),
    (year, municipality),
    (year, municipality, building_type),
    (year, municipality, postal_code),
    (year, municipality, postal_code, building_type)
)
