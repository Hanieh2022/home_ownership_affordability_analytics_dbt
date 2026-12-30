-- Prices and incomes are yearly, so average the monthly rate over complete years.
select
    year,
    avg(mortgage_rate_pct) as mortgage_rate_pct
from {{ ref('stg_ecb__mortgage_rates') }}
group by year
having count(*) = 12
