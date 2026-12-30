-- Medians cannot be combined exactly, so region and municipality incomes are
-- household-weighted averages of the postal area medians.
with income as (
    select
        areas.municipality,
        facts.postal_code,
        facts.year,
        facts.household_count,
        facts.median_income,
        case when facts.median_income is not null then facts.household_count end as weight
    from {{ ref('fct_household_income') }} as facts
    inner join {{ ref('dim_postal_area') }} as areas
        on facts.postal_code = areas.postal_code
),

aggregated as (
    select
        {{ geography_level() }} as geography_level,
        {{ geography_id() }} as geography_id,
        year,
        sum(household_count) as household_count,
        sum(median_income * weight) / nullif(sum(weight), 0) as median_income
    from income
    group by grouping sets (
        (year),
        (year, municipality),
        (year, municipality, postal_code)
    )
)

select
    current_year.*,
    (current_year.median_income / nullif(base_year.median_income, 0) - 1) * 100
        as income_growth_pct
from aggregated as current_year
left join aggregated as base_year
    on
        current_year.geography_level = base_year.geography_level
        and current_year.geography_id = base_year.geography_id
        and base_year.year = {{ var('base_year') }}
