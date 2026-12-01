import gzip
import importlib

import pandas as pd

geography = importlib.import_module("02_geography")

YELLOWSTONE = [
    "WY|001|RIW|Yellowstone National Park|WY001|Park|56029|M|nw|44.6|-110.5",
    "WY|001|RIW|Yellowstone National Park|WY001|Fremont|16043|M|nw|44.6|-110.5",
    "WY|001|RIW|Yellowstone National Park|WY001|Gallatin|30031|M|nw|44.6|-110.5",
]
WRAPPED = ["AN|345|OKX|South Shore Bays from Jones Inlet", "|ANZ345|||||40.7|-72.9"]


def zones(lines):
    return pd.DataFrame([line.split("|") for line in lines], columns=geography.DBX_COLUMNS)


def test_read_dbx_handles_gzip_crlf_and_wrapped_lines(tmp_path):
    text = "\r\n".join(YELLOWSTONE + WRAPPED).encode("latin-1")
    (tmp_path / "plain.dbx").write_bytes(text)
    (tmp_path / "packed.dbx").write_bytes(gzip.compress(text))
    for name in ("plain.dbx", "packed.dbx"):
        table, bad_lines = geography.read_dbx(tmp_path / name)
        assert len(table) == 3 and bad_lines == 2
        assert list(table.lon) == ["-110.5"] * 3


def test_effective_date():
    assert geography.effective_date("bp28de04.dbx") == pd.Timestamp("2004-12-28")
    assert geography.effective_date("bp10nv20.dbx") == pd.Timestamp("2020-11-10")
    assert geography.effective_date("bp16ap26.dbx") == pd.Timestamp("2026-04-16")


def test_zone_key_uses_the_zone_state():
    table = geography.zone_counties(zones(YELLOWSTONE))
    assert set(table.zone) == {"56001"}
    assert set(table.fips) == {"56029", "16043", "30031"}


def test_zone_counties_recodes_dedupes_and_drops_territories():
    lines = [
        "AK|131|AFC|Copper River Basin|AK131|Copper River|02066|A|sc|62.1|-145.0",
        "AK|131|AFC|Copper River Basin|AK131|Copper River|02066|A|sc|62.3|-145.2",
        "CA|552|SGX|Orange County Coastal|CA552|Orange|6059|P|sw|33.6|-117.8",
        "PR|001|SJU|San Juan|PR001|San Juan|72127|A|ne|18.4|-66.1",
    ]
    table = geography.zone_counties(zones(lines))
    assert table.to_dict("records") == [{"zone": "02131", "fips": "02261"}, {"zone": "06552", "fips": "06059"}]


def test_crosswalk_has_no_chains():
    assert not set(geography.CROSSWALK) & set(geography.CROSSWALK.values())
