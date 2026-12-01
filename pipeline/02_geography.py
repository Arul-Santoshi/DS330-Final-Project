"""
Build the county list, the FIPS crosswalk and the zone-to-county table.

Reads data/raw/boundaries/counties-10m.json and data/raw/nws/bp*.dbx.
Writes data/processed/counties.csv, data/interim/fips_crosswalk.csv and
data/interim/zone_county.csv (one row per zone file, zone and county).

    py pipeline\\02_geography.py
"""

import gzip
import json
from pathlib import Path

import pandas as pd

from common import STATE_FIPS, log

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

CROSSWALK = {
    "12025": "12086",  # Dade -> Miami-Dade, 1997
    "51560": "51005",  # Clifton Forge city -> Alleghany, 2001
    "51515": "51019",  # Bedford city -> Bedford County, 2013
    "46113": "46102",  # Shannon -> Oglala Lakota, 2015
    "02270": "02158",  # Wade Hampton -> Kusilvak, 2015
    "02063": "02261",  # Chugach -> Valdez-Cordova, split in 2019
    "02066": "02261",  # Copper River -> Valdez-Cordova, split in 2019
}
MONTHS = {"ja": 1, "fe": 2, "mr": 3, "ap": 4, "my": 5, "jn": 6, "jl": 7, "au": 8, "se": 9, "oc": 10, "nv": 11, "de": 12}
DBX_COLUMNS = ["state", "zone", "cwa", "name", "state_zone", "county", "fips", "time_zone", "fe_area", "lat", "lon"]


def load_counties():
    topo = json.loads((RAW / "boundaries" / "counties-10m.json").read_text())
    counties = pd.DataFrame([{"fips": g["id"], "county_name": g["properties"]["name"]}
                             for g in topo["objects"]["counties"]["geometries"]])
    counties["state_fips"] = counties.fips.str[:2]
    counties["state_abbr"] = counties.state_fips.map({v: k for k, v in STATE_FIPS.items()})
    return counties[["fips", "state_fips", "state_abbr", "county_name"]]


def read_dbx(path):
    data = path.read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    rows = [line.split("|") for line in data.decode("latin-1").splitlines()]
    good = [r for r in rows if len(r) == len(DBX_COLUMNS)]
    return pd.DataFrame(good, columns=DBX_COLUMNS), len(rows) - len(good)


def effective_date(name):
    return pd.Timestamp(2000 + int(name[6:8]), MONTHS[name[4:6]], int(name[2:4]))


def zone_counties(zones):
    # the key uses the zone's state: a zone can cover counties in other states (WY001, Yellowstone)
    table = pd.DataFrame({
        "zone": zones.state.map(STATE_FIPS) + zones.zone.str.strip().str.zfill(3),
        "fips": zones.fips.str.strip().str.zfill(5).replace(CROSSWALK),
    })
    return table.dropna().drop_duplicates()


def write_csv(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    df.to_csv(part, index=False)
    part.replace(path)


def main():
    counties = load_counties()
    log("02_geography", "us_atlas_loaded", counties=len(counties))
    outside = counties.state_abbr.isna()
    log("02_geography", "dropped_out_of_scope", counties=int(outside.sum()), reason="territories")
    counties = counties[~outside].sort_values("fips")
    ids = set(counties.fips)

    tables = []
    for path in sorted((RAW / "nws").glob("bp*.dbx"), key=lambda p: effective_date(p.name)):
        zones, bad_lines = read_dbx(path)
        table = zone_counties(zones)
        unknown = ~table.fips.isin(ids)
        log("02_geography", "zone_file", file=path.name, effective=effective_date(path.name).date(),
            rows=len(zones), bad_lines=bad_lines, out_of_scope_rows=int(zones.state.map(STATE_FIPS).isna().sum()),
            pairs=int((~unknown).sum()), dropped_unknown_county=int(unknown.sum()))
        tables.append(table[~unknown].assign(zone_file=path.name, effective_date=effective_date(path.name).date()))
    zone_county = (pd.concat(tables)[["zone_file", "effective_date", "zone", "fips"]]
                   .sort_values(["effective_date", "zone", "fips"]))
    crosswalk = pd.DataFrame(sorted(CROSSWALK.items()), columns=["old_fips", "fips"])

    assert counties.fips.is_unique and counties.state_fips.nunique() == len(STATE_FIPS)
    assert set(crosswalk.fips) <= ids and not set(crosswalk.old_fips) & ids
    assert not zone_county.duplicated(["zone_file", "zone", "fips"]).any()
    assert zone_county.notna().all().all() and zone_county.zone.str.len().eq(5).all()

    write_csv(counties, ROOT / "data" / "processed" / "counties.csv")
    write_csv(crosswalk, ROOT / "data" / "interim" / "fips_crosswalk.csv")
    write_csv(zone_county, ROOT / "data" / "interim" / "zone_county.csv")
    log("02_geography", "written", counties=len(counties), crosswalk=len(crosswalk),
        zone_county=len(zone_county), zone_files=zone_county.zone_file.nunique(), zones=zone_county.zone.nunique())


if __name__ == "__main__":
    main()
