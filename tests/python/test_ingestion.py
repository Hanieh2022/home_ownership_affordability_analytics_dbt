import pytest

from ingestion.ecb import parse_csv
from ingestion.models import Dataset
from ingestion.pxweb import PxWebSource, build_queries, parse_json_stat, select_values
from ingestion.warehouse import MergeStatements

DIMENSIONS = {
    "postal_code": {
        "code_prefix": "postinumeroalue",
        "label_column": "postal_area",
        "pattern": r"^0[0-2]\d{3}$",
    },
    "year": {"code_prefix": "timeperiod", "min_value": "2015"},
}
VARIABLES = [
    {"code": "postinumeroalue_4_20270101", "values": ["SSS", "00100", "02100", "33100"]},
    {"code": "timeperiod_y", "values": ["2014", "2015", "2025"]},
]


def source_with_folders(folders):
    source = PxWebSource(
        {"folder": "paavo", "table": "12f3", "release_folders": True}, session=None
    )
    source._list = folders.__getitem__
    return source


def test_selection_survives_new_version_dates_and_picks_up_new_years():
    selection = select_values(VARIABLES, DIMENSIONS)
    assert selection["postal_code"]["code"] == "postinumeroalue_4_20270101"
    assert selection["postal_code"]["values"] == ["00100", "02100"]
    assert selection["year"]["values"] == ["2015", "2025"]


def test_unknown_field_is_an_error():
    with pytest.raises(LookupError, match="sukupuoli"):
        select_values([*VARIABLES, {"code": "sukupuoli", "values": ["1"]}], DIMENSIONS)


def test_removed_code_is_an_error():
    dimensions = {**DIMENSIONS, "year": {"code_prefix": "timeperiod", "values": ["1999"]}}
    with pytest.raises(LookupError, match="1999"):
        select_values(VARIABLES, dimensions)


def test_newest_release_folder_wins():
    source = source_with_folders({
        "paavo": [{"id": "2026"}, {"id": "2027"}, {"id": "Labour market 2017"}],
        "paavo/2027": [{"id": "12f3_ja2027.px", "updated": "2027-01-26"}],
        "paavo/2026": [{"id": "12f3_ja2026.px", "updated": "2026-11-03"}],
    })
    assert source.fingerprint() == "paavo/2027/12f3_ja2027.px@2027-01-26"


def test_empty_new_release_folder_falls_back():
    source = source_with_folders({
        "paavo": [{"id": "2026"}, {"id": "2027"}],
        "paavo/2027": [],
        "paavo/2026": [{"id": "12f3_ja2026.px", "updated": "2026-11-03"}],
    })
    assert source.fingerprint() == "paavo/2026/12f3_ja2026.px@2026-11-03"


def test_queries_are_split_without_losing_values():
    selection = {
        "a": {"code": "a", "values": ["1", "2", "3"]},
        "b": {"code": "b", "values": ["x", "y"]},
    }
    queries = build_queries(selection, max_cells=4)
    chunks = [query["query"][0]["selection"]["values"] for query in queries]
    assert chunks == [["1", "2"], ["3"]]


def test_json_stat_cells_match_their_labels():
    payload = {
        "id": ["timeperiod_y", "postinumeroalue_4_20270101"],
        "dimension": {
            "timeperiod_y": {"category": {"index": {"2025": 1, "2015": 0}}},
            "postinumeroalue_4_20270101": {
                "category": {
                    "index": {"00100": 0, "02100": 1},
                    "label": {"00100": "Center", "02100": "Tapiola"},
                }
            },
        },
        "value": [1, 2, 3, None],
        "status": {"3": "..."},
    }
    rows = parse_json_stat(payload, select_values(VARIABLES, DIMENSIONS), DIMENSIONS)
    assert rows[1] == {
        "year": "2015", "postal_code": "02100", "postal_area": "Tapiola",
        "value": 2, "status": None,
    }
    assert rows[3]["value"] is None and rows[3]["status"] == "..."


def test_ecb_csv():
    rows = parse_csv("TIME_PERIOD,OBS_VALUE,OBS_STATUS\n2024-10,3.45,A\n2024-11,,M\n")
    assert rows[0] == {"month": "2024-10", "value": 3.45, "status": "A"}
    assert rows[1]["value"] is None


@pytest.mark.parametrize(
    "rows, message",
    [
        ([], "no rows"),
        ([{"month": "2024-10", "value": None}], "empty values"),
        ([{"month": "2024-10", "value": 1}] * 2, "duplicate"),
    ],
)
def test_bad_responses_are_rejected(rows, message):
    with pytest.raises(ValueError, match=message):
        Dataset(["month"], [], rows).validate()


def test_merge_only_updates_revised_rows():
    sql = MergeStatements("rates", Dataset(["month"], ["status"], []))
    assert "on t.month = s.month" in sql.merge
    assert "t.status is distinct from s.status or t.value is distinct from s.value" in sql.merge


def test_delete_compares_target_with_staged_rows():
    sql = MergeStatements("rates", Dataset(["month"], [], []))
    assert sql.delete_missing == (
        "delete from rates where not exists "
        "(select 1 from rates_staged s where rates.month = s.month)"
    )
