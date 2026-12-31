# Can a typical household afford a home in the Helsinki area?

An analytics engineering project that measures how affordable it is to **buy** a home in
Helsinki, Espoo, Vantaa and Kauniainen, by postal code, since 2015.

It uses public data, a tested dbt project on Snowflake, and a pipeline that checks for new
releases every day, loads only what changed, and reports to Slack.

## Why I built it

The idea for this project comes from my own house hunting in Finland as an international. I built it
to help myself, and people in the same situation, understand our purchasing power and options, and
decide with open eyes.

I originally built it with dbt, PostgreSQL and Power BI. To bring the power of AI into my work, I
then had Claude go through the whole project with me: improving the metric definitions, dbt models
and dashboard design, moving it to Snowflake, and adding an automated, scheduled data refresh. I
checked the data quality and validated the calculated numbers manually myself.

![Power BI dashboard: price to income, mortgage burden, home prices and median income in the Helsinki metropolitan area](images/dashboard.png)

Data: Statistics Finland (prices, incomes and 2026 postal code areas limited to the four
municipalities, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) and the European Central
Bank (mortgage rates).

## Metrics

| Metric | Definition |
|---|---|
| **Price to income** | Price of a 60 m² home ÷ the region's median yearly household income |
| **Mortgage burden** | Monthly loan payment ÷ the region's median monthly household income |
| **Home price** | Average price per m² × home size |
| **Median household income** | The region's yearly median, used in both affordability measures |
| **Price growth** | Change since 2015, comparing only areas and building types sold in both years |
| **Income growth** | Change in median household income since 2015 |

- Income is after tax and per household. Every area is compared with the income of the whole region,
  because the question is where a typical household could buy.
- The loan payment assumes a 15% down payment, a 25-year loan and that year's average interest rate.
  Housing company charges (*hoitovastike*) are not included.
- Prices cover existing homes in housing companies. Areas with too few sales have no value.
- Regional and municipal incomes are household-weighted averages of postal area medians.

## dbt models

```mermaid
flowchart LR
    RAW[("raw")] --> STG["staging"] --> INT["intermediate"] --> CORE["marts: core"] --> REP["marts: reporting"] --> PBI["Power BI"]
```

| Layer | Models | Purpose |
|---|---|---|
| Staging | `stg_statfin__house_prices`, `stg_statfin__household_income`, `stg_ecb__mortgage_rates` | Clean, typed source data |
| Intermediate | `int_postal_areas`, `int_mortgage_rates__yearly` | Shared logic |
| Core | `dim_postal_area`, `fct_house_prices`, `fct_household_income` | Dimension and incremental facts |
| Reporting | `agg_house_prices`, `agg_household_income`, `rpt_home_affordability` | Metrics by region, municipality and postal area |

The fact tables are incremental, so only new or revised rows are processed. The models are covered by
37 data tests and a unit test. Power BI reads one table, `rpt_home_affordability`.

## Project structure

```text
ingestion/           Downloads sources and loads only changes into Snowflake
models/              dbt models: staging, intermediate, marts
macros/              Shared SQL: mortgage payment, geography levels, deletes
tests/               dbt and Python tests
snowflake/           Warehouse and access setup
powerbi/             Dashboard as a Power BI project
scripts/             Key generation and Slack messages
.github/workflows/   Daily data refresh with Slack alerts, and pull request checks
```
