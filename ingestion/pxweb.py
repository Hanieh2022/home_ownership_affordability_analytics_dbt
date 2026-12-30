"""Statistics Finland (PxWeb API) source."""

import re
from itertools import product
from math import prod
from urllib.parse import quote

from ingestion.http import request
from ingestion.models import Dataset

BASE_URL = "https://pxdata.stat.fi/PxWeb/api/v1/en"
MAX_CELLS = 100_000  # the API allows 120,000 per request


class PxWebSource:
    def __init__(self, config: dict, session):
        self.config = config
        self.session = session
        self._table_path = None

    def fingerprint(self) -> str:
        """Changes whenever Statistics Finland publishes a new version."""
        self._table_path, updated = self._find_table()
        return f"{self._table_path}@{updated}"

    def fetch(self) -> Dataset:
        if self._table_path is None:
            self.fingerprint()
        url = self._url(self._table_path)
        metadata = request(self.session, "GET", url).json()
        selection = select_values(metadata["variables"], self.config["dimensions"])

        rows = []
        for query in build_queries(selection):
            payload = request(self.session, "POST", url, json=query).json()
            rows.extend(parse_json_stat(payload, selection, self.config["dimensions"]))

        labels = [
            settings["label_column"]
            for settings in self.config["dimensions"].values()
            if "label_column" in settings
        ]
        return Dataset(list(self.config["dimensions"]), [*labels, "status"], rows)

    def _find_table(self) -> tuple[str, str]:
        folder, table = self.config["folder"], self.config["table"]
        folders = [folder]
        if self.config.get("release_folders"):
            years = [i["id"] for i in self._list(folder) if re.fullmatch(r"\d{4}", i["id"])]
            folders = [f"{folder}/{year}" for year in sorted(years, reverse=True)]

        # A new release folder can appear before its tables, so fall back to older ones.
        for candidate in folders:
            for item in self._list(candidate):
                if re.search(rf"(^|_){re.escape(table)}(_|\.)", item["id"]):
                    return f"{candidate}/{item['id']}", item["updated"]
        raise LookupError(f"table {table} was not found under {folder}")

    def _list(self, folder: str) -> list[dict]:
        return request(self.session, "GET", self._url(folder) + "/").json()

    @staticmethod
    def _url(path: str) -> str:
        return f"{BASE_URL}/{quote(path)}"


def select_values(variables: list[dict], dimensions: dict) -> dict[str, dict]:
    """Match configured dimensions to the table's fields and choose which codes to load."""
    selection = {}
    for name, settings in dimensions.items():
        matches = [v for v in variables if v["code"].startswith(settings["code_prefix"])]
        if len(matches) != 1:
            raise LookupError(
                f"expected one field starting with {settings['code_prefix']!r}, "
                f"found {[v['code'] for v in matches]} in {[v['code'] for v in variables]}"
            )
        available = matches[0]["values"]
        wanted = settings.get("values", available)
        missing = set(wanted) - set(available)
        if missing:
            raise LookupError(f"{name}: codes no longer exist: {sorted(missing)}")

        values = [
            code
            for code in wanted
            if re.search(settings.get("pattern", ""), code)
            and code >= settings.get("min_value", "")
        ]
        if not values:
            raise LookupError(f"{name}: no codes match the configuration")
        selection[name] = {"code": matches[0]["code"], "values": values}

    unused = {v["code"] for v in variables} - {s["code"] for s in selection.values()}
    if unused:
        raise LookupError(f"the table has fields missing from sources.yml: {sorted(unused)}")
    return selection


def build_queries(selection: dict[str, dict], max_cells: int = MAX_CELLS) -> list[dict]:
    """Split the request along the first dimension to stay under the API's cell limit."""
    first, *others = selection.values()
    cells_per_value = prod(len(field["values"]) for field in others)
    size = max(1, max_cells // cells_per_value)

    queries = []
    for start in range(0, len(first["values"]), size):
        chunk = {"code": first["code"], "values": first["values"][start : start + size]}
        queries.append(
            {
                "query": [
                    {
                        "code": field["code"],
                        "selection": {"filter": "item", "values": field["values"]},
                    }
                    for field in [chunk, *others]
                ],
                "response": {"format": "json-stat2"},
            }
        )
    return queries


def parse_json_stat(payload: dict, selection: dict, dimensions: dict) -> list[dict]:
    """Turn a JSON-stat 2 response into one row per cell."""
    names = {field["code"]: name for name, field in selection.items()}
    fields = []
    for code in payload["id"]:
        category = payload["dimension"][code]["category"]
        index = category["index"]
        codes = sorted(index, key=index.get) if isinstance(index, dict) else index
        fields.append((names[code], codes, category.get("label", {})))

    values, statuses = payload["value"], payload.get("status") or {}
    expected = prod(len(codes) for _, codes, _ in fields)
    if isinstance(values, list) and len(values) != expected:
        raise ValueError(f"expected {expected} cells, received {len(values)}")

    def lookup(container, position):
        if isinstance(container, dict):
            return container.get(str(position))
        return container[position]

    rows = []
    for position, codes in enumerate(product(*(codes for _, codes, _ in fields))):
        row = {"value": lookup(values, position), "status": lookup(statuses, position)}
        for (name, _, labels), code in zip(fields, codes):
            row[name] = code
            if label_column := dimensions[name].get("label_column"):
                row[label_column] = labels.get(code)
        rows.append(row)
    return rows
