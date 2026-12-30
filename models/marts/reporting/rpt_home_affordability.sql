-- One row per geography, building type and year: the only table the dashboard needs.
with prices as (
    select
        *,
        price_per_m2 * {{ var('home_size_m2') }} as home_price
    from {{ ref('agg_house_prices') }}
),

income as (
    select * from {{ ref('agg_household_income') }}
),

-- Every area is compared with the region's income: "where could a typical household buy?"
-- Local income would make expensive areas look affordable because their residents earn more.
regional_income as (
    select year, median_income
    from income
    where geography_level = 'region'
),

updates as (
    select max(loaded_at) as loaded_at
    from (
        select loaded_at from {{ ref('fct_house_prices') }}
        union all
        select loaded_at from {{ ref('fct_household_income') }}
    ) as facts
),

measures as (
    select
        prices.*,
        areas.area_name,
        case
            when prices.geography_level = 'municipality' then prices.geography_id
            else areas.municipality
        end as municipality,
        income.household_count,
        income.median_income as local_median_income,
        income.income_growth_pct as local_income_growth_pct,
        regional_income.median_income as regional_median_income,
        rates.mortgage_rate_pct,
        updates.loaded_at,
        {{ monthly_mortgage_payment(
            'prices.home_price * (1 - ' ~ var('down_payment_share') ~ ')',
            'rates.mortgage_rate_pct',
            var('loan_term_years')
        ) }} as monthly_payment
    from prices
    left join {{ ref('dim_postal_area') }} as areas
        on prices.geography_level = 'postal_area' and prices.geography_id = areas.postal_code
    left join income
        on
            prices.geography_level = income.geography_level
            and prices.geography_id = income.geography_id
            and prices.year = income.year
    left join regional_income
        on prices.year = regional_income.year
    left join {{ ref('int_mortgage_rates__yearly') }} as rates
        on prices.year = rates.year
    cross join updates
)

select
    {{ dbt_utils.generate_surrogate_key(
        ['geography_level', 'geography_id', 'building_type', 'year']
    ) }} as affordability_id,
    geography_level,
    geography_id,
    municipality,
    case geography_level
        when 'region' then 'Helsinki metropolitan area'
        when 'municipality' then geography_id
        else area_name
    end as geography_name,
    building_type,
    year,
    -- The newest year with prices, income and mortgage rates all available.
    coalesce(
        year = max(case when monthly_payment / regional_median_income is not null then year end)
            over (),
        false
    ) as is_headline_year,
    sales_count,
    household_count,
    round(price_per_m2, 0) as price_per_m2,
    round(price_growth_pct, 2) as price_growth_pct,
    round(home_price, 0) as home_price,
    round(local_median_income, 0) as local_median_income,
    round(local_income_growth_pct, 2) as local_income_growth_pct,
    round(regional_median_income, 0) as regional_median_income,
    round(home_price / regional_median_income, 2) as price_to_income,
    round(mortgage_rate_pct, 2) as mortgage_rate_pct,
    round(monthly_payment, 0) as monthly_payment,
    round(monthly_payment / (regional_median_income / 12) * 100, 1) as mortgage_burden_pct,
    cast(loaded_at as date) as data_updated_on
from measures
