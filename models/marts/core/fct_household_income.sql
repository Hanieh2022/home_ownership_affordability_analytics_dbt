{{
    config(
        materialized='incremental',
        unique_key=['postal_code', 'year'],
        post_hook="{{ delete_rows_missing_from(ref('stg_statfin__household_income'), ['postal_code', 'year']) }}"
    )
}}

select
    income.postal_code,
    income.year,
    income.household_count,
    income.median_income,
    income.loaded_at
from {{ ref('stg_statfin__household_income') }} as income
inner join {{ ref('dim_postal_area') }} as areas
    on income.postal_code = areas.postal_code

{% if is_incremental() %}
where income.loaded_at > (select max(loaded_at) from {{ this }})
{% endif %}
