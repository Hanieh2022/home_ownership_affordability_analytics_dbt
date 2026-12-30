{{
    config(
        materialized='incremental',
        unique_key=['postal_code', 'building_type_code', 'year'],
        post_hook="{{ delete_rows_missing_from(ref('stg_statfin__house_prices'), ['postal_code', 'building_type_code', 'year']) }}"
    )
}}

select
    prices.postal_code,
    prices.building_type_code,
    prices.building_type,
    prices.year,
    prices.price_per_m2,
    prices.sales_count,
    prices.loaded_at
from {{ ref('stg_statfin__house_prices') }} as prices
inner join {{ ref('dim_postal_area') }} as areas
    on prices.postal_code = areas.postal_code

{% if is_incremental() %}
where prices.loaded_at > (select max(loaded_at) from {{ this }})
{% endif %}
