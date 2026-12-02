import importlib

import pandas as pd

migration = importlib.import_module("05_migration")

HEADER = "y1_statefips,y1_countyfips,y2_statefips,y2_countyfips,y2_state,y2_countyname,n1,n2,agi"


def rows(*pairs):
    return pd.DataFrame([{"origin": o, "dest": d, "households": 50, "people": 90, "agi_thousands": 900}
                         for o, d in pairs])


def test_read_irs_pads_codes_and_reads_minus_one_as_suppressed(tmp_path):
    text = HEADER + "\n1,1,1,3,AL,Baldwin County,25,40,-300\n1,1,58,0,AL,Other flows - Same State,-1,-1,-1\n"
    (tmp_path / "countyoutflow2122.csv").write_bytes(b"\xef\xbb\xbf" + text.encode())
    table = migration.read_irs(tmp_path / "countyoutflow2122.csv")
    assert list(table.origin) == ["01001", "01001"] and list(table.dest) == ["01003", "58000"]
    assert table.agi_thousands[0] == -300
    assert table[["households", "people", "agi_thousands"]].iloc[1].isna().all()


def test_county_to_county_keeps_only_moves_between_real_counties():
    table = rows(("01001", "01003"), ("01001", "01001"), ("01001", "97000"), ("01001", "59003"),
                 ("01000", "13121"), ("57009", "01001"), ("96000", "01003"))
    kept = migration.county_to_county(table)
    assert list(zip(kept.origin, kept.dest)) == [("01001", "01003")]


def test_county_totals_use_the_total_us_rows():
    inflow = rows(("97000", "01001"), ("96000", "01001"), ("97000", "01000"), ("01003", "01001"))
    outflow = rows(("01001", "97000"), ("01001", "98000"))
    outflow.loc[0, ["households", "people"]] = [40, 70]
    totals = migration.county_totals(inflow, outflow)
    assert totals.to_dict("records") == [
        {"fips": "01001", "in_households": 50, "in_people": 90, "out_households": 40, "out_people": 70}]
