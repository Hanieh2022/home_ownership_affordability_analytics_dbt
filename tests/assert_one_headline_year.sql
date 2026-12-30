-- The dashboard cards need exactly one headline year, with both measures for the region.
select
    count(distinct year) as headline_years,
    count(price_to_income) as price_to_income_values,
    count(mortgage_burden_pct) as mortgage_burden_values
from {{ ref('rpt_home_affordability') }}
where
    is_headline_year
    and geography_level = 'region'
    and building_type = 'All types'
having
    count(distinct year) != 1
    or count(price_to_income) != 1
    or count(mortgage_burden_pct) != 1
