"""European Central Bank Data Portal source."""

import csv
import hashlib
from io import StringIO

from ingestion.http import request
from ingestion.models import Dataset

BASE_URL = "https://data-api.ecb.europa.eu/service/data"


class EcbSource:
    def __init__(self, config: dict, session):
        self.config = config
        self.session = session
        self._rows = None

    def fingerprint(self) -> str:
        """The series is tiny, so download it and compare the content itself."""
        self._rows = self._download()
        content = repr([(row["month"], row["value"]) for row in self._rows])
        return hashlib.sha256(content.encode()).hexdigest()

    def fetch(self) -> Dataset:
        if self._rows is None:
            self.fingerprint()
        return Dataset(["month"], ["status"], self._rows)

    def _download(self) -> list[dict]:
        response = request(
            self.session,
            "GET",
            f"{BASE_URL}/{self.config['series']}",
            params={"format": "csvdata", "startPeriod": self.config["start_period"]},
        )
        return parse_csv(response.text)


def parse_csv(text: str) -> list[dict]:
    return [
        {
            "month": row["TIME_PERIOD"],
            "value": float(row["OBS_VALUE"]) if row["OBS_VALUE"] else None,
            "status": row.get("OBS_STATUS"),
        }
        for row in csv.DictReader(StringIO(text))
    ]
