-- Read-only access for Power BI. Run once in Snowflake as ACCOUNTADMIN, before dbt build:
-- dbt grants this role access to the dashboard table.
-- Before running: replace <PUBLIC_KEY> with the output of
-- python scripts/generate_key.py fha_reader

use role accountadmin;

create role if not exists fha_reader;
grant role fha_reader to role sysadmin;

grant usage on warehouse fha_wh to role fha_reader;

-- Opens the databases and schemas, but no tables. Only dbt decides which tables can be read.
grant usage on database fha_dev to role fha_reader;
grant usage on database fha_prod to role fha_reader;
grant usage on all schemas in database fha_dev to role fha_reader;
grant usage on all schemas in database fha_prod to role fha_reader;
grant usage on future schemas in database fha_dev to role fha_reader;
grant usage on future schemas in database fha_prod to role fha_reader;

create user if not exists fha_reader
  type = service
  default_role = fha_reader
  default_warehouse = fha_wh
  rsa_public_key = '<PUBLIC_KEY>';

grant role fha_reader to user fha_reader;
