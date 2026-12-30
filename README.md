# Can a typical household afford a home in the Helsinki area?

An analytics engineering project that measures how affordable it is to **buy** a home in
Helsinki, Espoo, Vantaa and Kauniainen, by postal code, since 2015.

It uses public data, a tested dbt project on Snowflake, and a pipeline that checks for new
releases every day, loads only what changed, and reports to Slack.

## What the data says

A typical 60 m² home in the Helsinki metropolitan area, all building types:

| | 2015 | 2021 | 2024 |
|---|---:|---:|---:|
| **Price-to-income multiple** | 6.5 | 7.5 | 6.3 |
| **Mortgage burden** (share of income) | 26.2% | 27.9% | 33.5% |
| Average rate on new home loans | 1.36% | 0.75% | 3.89% |
| Average price per m² | €3,952 | €4,897 | €4,548 |

**Homes became cheaper relative to income, but harder to pay for.** From 2015 to 2024 incomes
grew by 19% and like-for-like prices by 12%, yet higher interest rates pushed the monthly
payment from about a quarter of income to a third.

The multiple also varies widely within the region. In 2024 it was 7.2 in Helsinki, 6.2 in
Kauniainen, 5.4 in Espoo and 4.0 in Vantaa.

## How it works

```mermaid
flowchart LR
    SF["Statistics Finland<br/>prices, incomes"] --> ING
    ECB["European Central Bank<br/>mortgage rates"] --> ING
    ING["Python ingestion<br/>new release?"] -->|changed rows only| RAW
    subgraph Snowflake
        RAW[("raw")] --> STG["staging"] --> INT["intermediate"] --> CORE["marts: core"] --> REP["marts: reporting"]
    end
    REP --> PBI["Power BI"]
    GHA["GitHub Actions<br/>daily"] -.-> ING
    GHA -.->|new data or failure| SLACK["Slack"]
```

| Layer | Tool |
|---|---|
| Ingestion | Python |
| Warehouse | Snowflake |
| Transformation and tests | dbt |
| Automation and alerts | GitHub Actions, Slack |
| Dashboard | Power BI |

### Data sources

| Data | Source | Updated |
|---|---|---|
| Price per m² and number of sales, old dwellings in housing companies | Statistics Finland, table 13mu | Yearly figures |
| Median disposable household income and number of households | Statistics Finland, Paavo table 12f3 | Yearly, in January |
| Average rate on new home loans in Finland | European Central Bank, MFI interest rate statistics | Monthly |

The dashboard map uses Statistics Finland's postal code areas for 2026, downloaded on 30 December
2026 under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and limited to the four
municipalities.

### Only new data is processed

1. **Detect.** Each source has a fingerprint: the release time for Statistics Finland, a hash of
   the content for the ECB. If it has not changed, nothing is loaded and Snowflake is not used.
2. **Load.** A new release is downloaded and compared with the `raw` table. Only new, revised and
   removed rows are changed, in one transaction. A load that would remove more than 10% of a
   table is cancelled.
3. **Transform.** The dbt fact tables are incremental and merge only the rows that the load
   touched. The small reporting tables are rebuilt.
4. **Report.** Slack gets a message when data changed or a run failed. A release counts as done
   only after dbt and its tests pass, so a failed run is retried the next day.

## Data model

| Layer | Models | Purpose |
|---|---|---|
| Staging | `stg_statfin__house_prices`, `stg_statfin__household_income`, `stg_ecb__mortgage_rates` | Clean, typed source data |
| Intermediate | `int_postal_areas`, `int_mortgage_rates__yearly` | Shared logic |
| Core | `dim_postal_area`, `fct_house_prices`, `fct_household_income` | Dimension and incremental facts |
| Reporting | `agg_house_prices`, `agg_household_income`, `rpt_home_affordability` | Measures by region, municipality and postal area |

Power BI reads one table, `rpt_home_affordability`, with one row per area, building type and
year. Rows at different levels overlap, so always filter to one `geography_level` and one
`building_type`.

### Measures

| Measure | Definition |
|---|---|
| **Price-to-income multiple** | Price of a 60 m² home ÷ the region's median yearly household income |
| **Mortgage burden** | Monthly loan payment ÷ the region's median monthly household income |
| Price growth | Change since 2015, comparing only areas and building types sold in both years |
| Income growth | Change in median household income since 2015 |

The loan payment assumes a 15% down payment, a 25-year term and that year's average rate. These
assumptions are variables in [dbt_project.yml](dbt_project.yml).

### Tests

- **dbt:** 37 data tests cover keys, relationships and plausible ranges. A unit test proves that
  a change in *which* homes were sold does not count as price growth.
- **Python:** 19 tests cover downloading, parsing, loading and alerts.
- **CI:** every pull request runs the Python tests and checks that the dbt project parses. The
  dbt tests need Snowflake, so they run in the pipeline.

## Dashboard

One page answers the question for the whole region, a municipality or a single postal area:

- **Key figures:** price-to-income multiple, mortgage burden, home price, and the number of postal
  areas where a home costs at most five yearly incomes
- **Trends:** prices against incomes since 2015, and mortgage burden by year
- **Comparison:** municipalities in 2015 and the latest year, a map, and a sortable table of postal
  areas

Filters for municipality, building type and home size change all the figures they apply to.

The dashboard is stored as text in [powerbi/](powerbi/), so changes can be reviewed like code. To
open it, use Power BI Desktop with [home_affordability.pbip](powerbi/home_affordability.pbip), set
`SnowflakeServer` under **Transform data** → **Edit parameters**, and sign in as `FHA_READER` with
its key pair.

## Design decisions

- **Every area is compared with the region's income, not its own.** The question is where a
  typical household could buy. Local income would make expensive areas look affordable because
  their residents earn more.
- **Income is after tax and per household**, because households buy homes together and pay from
  what they have left.
- **Two measures instead of one.** The multiple shows prices against income. The burden adds
  interest rates, which tell a different story after 2021.
- **The headline year is the newest year with prices, incomes and rates.** Prices are published
  before incomes, so the newest price year is often not complete.
- **Development and production are separate databases**, and the pipeline signs in with a key
  pair and a role that can only use this project's databases. A monthly credit limit caps cost.

## Limitations

- The housing company charge (*hoitovastike*) is not included, so real monthly costs are higher.
- Prices cover existing homes in housing companies, not new builds or detached houses.
- Statistics Finland hides prices based on too few sales, so some areas have no value. In 2024,
  146 of 163 postal areas have a multiple.
- Regional and municipal incomes are household-weighted averages of postal area medians, because
  medians cannot be combined exactly.
- Figures are not adjusted for inflation.

## Run it yourself

You need Python 3.10 or newer and a Snowflake account. The commands are for Windows PowerShell.

1. Install the packages:

   ```powershell
   git clone https://github.com/Hanieh2022/housing_affordability_analytics_dbt.git
   cd housing_affordability_analytics_dbt
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   ```

2. Run `python scripts/generate_key.py`. It saves a private key outside the repository and prints
   the public key.
3. Put the public key in [snowflake/setup.sql](snowflake/setup.sql) and run the script in
   Snowflake as `ACCOUNTADMIN`.
4. Do the same for the dashboard's read-only user: run `python scripts/generate_key.py fha_reader`,
   then [snowflake/dashboard_reader.sql](snowflake/dashboard_reader.sql). dbt needs this role to
   exist, because it grants it access to the dashboard table.
5. Copy `.env.example` to `.env` and fill it in.
6. Load the data and build the models in the development database:

   ```powershell
   dotenv run -- python -m ingestion --target dev
   dotenv run -- dbt deps
   dotenv run -- dbt build
   ```

To try the download without Snowflake, run `python -m ingestion --dry-run`.

To automate it, add these GitHub Actions secrets: `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`,
`SNOWFLAKE_PRIVATE_KEY` (the contents of the key file) and `SLACK_WEBHOOK_URL`. The
[pipeline](.github/workflows/pipeline.yml) then runs daily from the `main` branch, or on demand
from the Actions page.

## Project structure

```text
ingestion/           Downloads sources and merges changes into Snowflake
models/              dbt models: staging, intermediate, marts
macros/              Shared SQL: mortgage payment, geography levels, deletes
tests/               dbt and Python tests
snowflake/           One-time warehouse setup
powerbi/             Dashboard as a Power BI project (text files)
scripts/             Key generation and Slack messages
.github/workflows/   Daily pipeline and pull request checks
```
