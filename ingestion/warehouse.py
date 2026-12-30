"""Writes datasets to the RAW schema, changing only new or revised rows."""

import os
from dataclasses import dataclass

import snowflake.connector

from ingestion.models import Dataset

DATABASES = {"dev": "FHA_DEV", "prod": "FHA_PROD"}
BATCH_SIZE = 5_000
MAX_DELETE_SHARE = 0.10


@dataclass(frozen=True)
class LoadResult:
    inserted: int
    updated: int
    deleted: int

    @property
    def changed(self) -> bool:
        return bool(self.inserted or self.updated or self.deleted)


def connect(target: str):
    connection = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role="FHA_TRANSFORMER",
        warehouse="FHA_WH",
        database=DATABASES[target],
        autocommit=False,
        session_parameters={"QUERY_TAG": "fha_ingestion"},
    )
    with connection.cursor() as cursor:
        cursor.execute("create schema if not exists raw")
        cursor.execute("use schema raw")
        cursor.execute(
            """
            create table if not exists load_log (
                source varchar not null,
                fingerprint varchar not null,
                rows_inserted integer not null,
                rows_updated integer not null,
                rows_deleted integer not null,
                loaded_at timestamp_ltz not null default current_timestamp()
            )
            """
        )
    return connection


def load(connection, table: str, dataset: Dataset, fingerprint: str) -> LoadResult:
    """Merge a dataset into its table. Either everything is saved or nothing is."""
    sql = MergeStatements(table, dataset)
    with connection.cursor() as cursor:
        # Creating tables commits implicitly in Snowflake, so do it before the transaction.
        cursor.execute(sql.create_target)
        cursor.execute(sql.create_staged)
        try:
            cursor.execute("begin")
            rows = [tuple(row[column] for column in dataset.columns) for row in dataset.rows]
            for start in range(0, len(rows), BATCH_SIZE):
                cursor.executemany(sql.insert_staged, rows[start : start + BATCH_SIZE])

            existing = cursor.execute(f"select count(*) from {table}").fetchone()[0]
            inserted, updated = cursor.execute(sql.merge).fetchone()[:2]
            deleted = cursor.execute(sql.delete_missing).rowcount
            if existing and deleted / existing > MAX_DELETE_SHARE:
                raise ValueError(
                    f"{deleted} of {existing} rows are missing from the new data; "
                    "nothing was changed. Check the source before loading."
                )
            result = LoadResult(inserted, updated, deleted)
            cursor.execute(
                "insert into load_log "
                "(source, fingerprint, rows_inserted, rows_updated, rows_deleted) "
                "values (%s, %s, %s, %s, %s)",
                (table, fingerprint, inserted, updated, deleted),
            )
            cursor.execute("commit")
        except Exception:
            cursor.execute("rollback")
            raise
    return result


class MergeStatements:
    """SQL for one table. Names come from sources.yml, never from downloaded data."""

    def __init__(self, table: str, dataset: Dataset):
        columns = dataset.columns
        non_keys = [*dataset.attribute_columns, "value"]
        staged = f"{table}_staged"
        definitions = ", ".join(
            [f"{c} varchar not null" for c in dataset.key_columns]
            + [f"{c} varchar" for c in dataset.attribute_columns]
            + ["value number(18, 4)"]
        )
        same_key = " and ".join(f"t.{c} = s.{c}" for c in dataset.key_columns)
        is_revised = " or ".join(f"t.{c} is distinct from s.{c}" for c in non_keys)
        updates = ", ".join(f"{c} = s.{c}" for c in non_keys)
        names = ", ".join(columns)

        self.create_target = (
            f"create table if not exists {table} "
            f"({definitions}, loaded_at timestamp_ltz not null)"
        )
        self.create_staged = f"create or replace temporary table {staged} ({definitions})"
        self.insert_staged = (
            f"insert into {staged} ({names}) values ({', '.join(['%s'] * len(columns))})"
        )
        self.merge = (
            f"merge into {table} t using {staged} s on {same_key} "
            f"when matched and ({is_revised}) then update set "
            f"{updates}, loaded_at = current_timestamp() "
            f"when not matched then insert ({names}, loaded_at) "
            f"values ({', '.join(f's.{c}' for c in columns)}, current_timestamp())"
        )
        self.delete_missing = (
            f"delete from {table} where not exists "
            f"(select 1 from {staged} s where {same_key.replace('t.', f'{table}.')})"
        )
