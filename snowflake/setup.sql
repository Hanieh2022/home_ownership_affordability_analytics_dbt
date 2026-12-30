-- One-time Snowflake setup. Run in a Snowsight worksheet as ACCOUNTADMIN.
-- Before running: replace <PUBLIC_KEY> near the end with the output of
-- scripts/generate_key.py.

use role accountadmin;

-- Cost guard: suspends the warehouse once the monthly credit limit is reached.
create resource monitor if not exists fha_monitor
  with credit_quota = 5
  frequency = monthly
  start_timestamp = immediately
  triggers on 80 percent do notify
           on 100 percent do suspend;

create warehouse if not exists fha_wh
  warehouse_size = xsmall
  auto_suspend = 60
  auto_resume = true
  initially_suspended = true
  statement_timeout_in_seconds = 600;

alter warehouse fha_wh set resource_monitor = fha_monitor;

-- Separate databases, so development never touches what the dashboard reads.
create database if not exists fha_dev;
create database if not exists fha_prod;

-- Limited role: can build in these two databases and nothing else.
create role if not exists fha_transformer;
grant role fha_transformer to role sysadmin;

grant usage on warehouse fha_wh to role fha_transformer;
grant usage, create schema on database fha_dev to role fha_transformer;
grant usage, create schema on database fha_prod to role fha_transformer;

-- Service user: key pair only, no password login.
create user if not exists fha_pipeline
  type = service
  default_role = fha_transformer
  default_warehouse = fha_wh
  rsa_public_key = '<PUBLIC_KEY>';

grant role fha_transformer to user fha_pipeline;
