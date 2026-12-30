"""Check every source and load the ones that changed.

    python -m ingestion --target dev
    python -m ingestion --dry-run        download and validate, without Snowflake
"""

import argparse
import json
import logging
from pathlib import Path

import yaml

from ingestion.ecb import EcbSource
from ingestion.http import create_session
from ingestion.pxweb import PxWebSource

SOURCE_TYPES = {"pxweb": PxWebSource, "ecb": EcbSource}
log = logging.getLogger("ingestion")


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("snowflake").setLevel(logging.WARNING)

    sources = yaml.safe_load(Path(__file__).with_name("sources.yml").read_text("utf-8"))
    state_path = args.state_file or Path(".state") / f"{args.target}.json"
    state = json.loads(state_path.read_text("utf-8")) if state_path.exists() else {}
    session = create_session()
    connection = None
    failed = []

    try:
        for name, config in sources.items():
            # One failing source must not stop the others.
            try:
                source = SOURCE_TYPES[config["type"]](config, session)
                fingerprint = source.fingerprint()
                if state.get(name) == fingerprint and not (args.force or args.dry_run):
                    log.info("%s: no new release", name)
                    continue

                dataset = source.fetch()
                dataset.validate()
                if args.dry_run:
                    empty = sum(row["value"] is None for row in dataset.rows)
                    log.info("%s: %d rows, %d without a value", name, len(dataset.rows), empty)
                    log.info("%s: first %s", name, dataset.rows[0])
                    log.info("%s: last %s", name, dataset.rows[-1])
                    continue

                # Imported and connected only when needed, so quiet days cost nothing.
                from ingestion import warehouse

                connection = connection or warehouse.connect(args.target)
                result = warehouse.load(connection, name, dataset, fingerprint)
                log.info(
                    "%s: %d inserted, %d updated, %d deleted",
                    name, result.inserted, result.updated, result.deleted,
                )
                state[name] = fingerprint
                state_path.parent.mkdir(parents=True, exist_ok=True)
                state_path.write_text(json.dumps(state, indent=2), "utf-8")
            except Exception:
                log.exception("%s: failed", name)
                failed.append(name)
    finally:
        if connection:
            connection.close()

    if failed:
        log.error("failed sources: %s", ", ".join(failed))
    return 1 if failed else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="ingestion", description=__doc__)
    parser.add_argument("--target", choices=["dev", "prod"], default="dev")
    parser.add_argument("--state-file", type=Path, help="default: .state/<target>.json")
    parser.add_argument("--force", action="store_true", help="load even without a new release")
    parser.add_argument("--dry-run", action="store_true", help="download and validate only")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
