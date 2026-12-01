"""
Checks on the raw downloads: manifest hashes, encodings, geography codes, and how
well NOAA zone records match the NWS zone-county files. Reads data/raw/, writes nothing.

Run after 01_download.py:
    py pipeline\\check_raw.py
"""

import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

MONTHS = {"ja": 1, "fe": 2, "mr": 3, "ap": 4, "my": 5, "jn": 6, "jl": 7, "au": 8, "se": 9, "oc": 10, "nv": 11, "de": 12}
CURRENT_ZONE_FILES = ["bp18mr25.dbx", "bp16ap26.dbx"]
DBX_COLUMNS = ["state", "zone", "cwa", "name", "state_zone", "county", "fips", "time_zone", "fe_area", "lat", "lon"]
NOAA_COLUMNS = ["YEAR", "BEGIN_YEARMONTH", "BEGIN_DAY", "STATE_FIPS", "CZ_TYPE", "CZ_FIPS", "EVENT_TYPE",
                "DAMAGE_PROPERTY", "DAMAGE_CROPS"]
DAMAGE_UNITS = {"": 1, "H": 1e2, "K": 1e3, "M": 1e6, "B": 1e9}
HAZARD_TYPES = {
    "hurricane": ["Hurricane (Typhoon)", "Hurricane", "Tropical Storm", "Tropical Depression", "Storm Surge/Tide"],
    "flood": ["Flood", "Flash Flood", "Coastal Flood", "Lakeshore Flood", "Heavy Rain", "Debris Flow", "Seiche"],
    "severe_storm": ["Thunderstorm Wind", "Hail", "Tornado", "Lightning", "High Wind", "Strong Wind",
                     "Funnel Cloud", "Dust Storm", "Dust Devil"],
    "winter": ["Winter Storm", "Winter Weather", "Blizzard", "Heavy Snow", "Ice Storm", "Lake-Effect Snow", "Sleet",
               "Frost/Freeze", "Cold/Wind Chill", "Extreme Cold/Wind Chill", "Freezing Fog", "Avalanche"],
    "heat": ["Heat", "Excessive Heat", "Drought"],
    "wildfire": ["Wildfire"],
}


def log(stage, event, **fields):
    print(" ".join([f"stage={stage}", f"event={event}"] + [f"{k}={v}" for k, v in fields.items()]))


def codes(values):
    return ",".join(sorted(values)) or "none"


def pct(share):
    return round(100 * share, 2)


def is_utf8(path):
    try:
        path.read_bytes().decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def check_manifest():
    with open(RAW / "MANIFEST.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    listed = {(r["folder"], r["file"]) for r in rows}
    bad = [r["file"] for r in rows
           if not (RAW / r["folder"] / r["file"]).exists()
           or hashlib.sha256((RAW / r["folder"] / r["file"]).read_bytes()).hexdigest() != r["sha256"]]
    unlisted = [p.name for p in RAW.glob("*/*") if (p.parent.name, p.name) not in listed]
    log("check_raw", "manifest", files=len(rows), bad_hash=codes(bad), unlisted=codes(unlisted))


def check_cpi():
    cpi = pd.read_csv(RAW / "cpi" / "CPIAUCNS.csv", parse_dates=["observation_date"])
    months = cpi.dropna().groupby(cpi.observation_date.dt.year).size()
    blank = cpi[cpi.CPIAUCNS.isna()].observation_date.dt.strftime("%Y-%m")
    log("check_raw", "cpi", first_year=months.index.min(), last_year=months.index.max(),
        short_years=codes(f"{y}:{n}" for y, n in months[months < 12].items()), blank_months=codes(blank))


def us_atlas_ids():
    topo = json.loads((RAW / "boundaries" / "counties-10m.json").read_text())
    return {g["id"] for g in topo["objects"]["counties"]["geometries"]}


def check_us_atlas(ids):
    states = {i for i in ids if int(i[:2]) <= 56}
    log("check_raw", "us_atlas", counties=len(ids), states_and_dc=len(states),
        other_areas=codes({i[:2] for i in ids - states}), connecticut=codes(i for i in ids if i[:2] == "09"))


def check_census(ids):
    for name in ["co-est00int-tot.csv", "co-est2020-alldata.csv", "co-est2025-alldata.csv"]:
        path = RAW / "census" / name
        df = pd.read_csv(path, encoding="latin-1", dtype=str)
        counties = df[df.SUMLEV.astype(int) == 50]
        fips = set(counties.STATE.str.zfill(2) + counties.COUNTY.str.zfill(3))
        log("check_raw", "census", file=name, utf8=is_utf8(path), sumlev=codes(set(df.SUMLEV)),
            counties=len(fips), not_in_us_atlas=codes(fips - ids))

    lines = (RAW / "census" / "co-99-10.txt").read_text(encoding="latin-1").splitlines()
    rows = [line.split() for line in lines if re.match(r"^\d{4} \d{5}", line)]
    pop = pd.DataFrame({"year": [r[0] for r in rows], "fips": [r[1] for r in rows],
                        "population": [sum(map(int, r[2:])) for r in rows]})
    log("check_raw", "census", file="co-99-10.txt",
        counties_per_year=codes(set(pop.groupby("year").size().astype(str))),
        population_1996=pop[pop.year == "1996"].population.sum(), not_in_us_atlas=codes(set(pop.fips) - ids))


def read_irs(path):
    try:
        return pd.read_csv(path, dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(path, dtype=str, encoding="latin-1")


def mismatch(table, total, parts):
    complete = table.reindex(columns=[total] + parts).dropna()
    return f"{int((complete[total] != complete[parts].sum(axis=1)).sum())}/{len(complete)}"


def check_irs(ids):
    for path in sorted((RAW / "irs").glob("county*.csv")):
        df = read_irs(path)
        here, there = ("y2", "y1") if "inflow" in path.name else ("y1", "y2")
        unpadded = (df[f"{here}_statefips"].str.len() < 2).any()
        df["fips"] = df[f"{here}_statefips"].str.zfill(2) + df[f"{here}_countyfips"].str.zfill(3)
        df["other"] = df[f"{there}_statefips"].str.zfill(2) + df[f"{there}_countyfips"].str.zfill(3)
        df["n1"] = pd.to_numeric(df.n1).where(lambda n: n >= 0)
        df = df[df.fips.str[2:] != "000"]

        other_state = df.other.str[:2].astype(int)
        rows = df[other_state > 56].groupby(["fips", "other"]).n1
        s = rows.sum().where(rows.count() == rows.size()).unstack()
        real = df[(other_state <= 56) & (df.other.str[2:] != "000") & (df.other != df.fips)]
        s["flows"] = real.groupby("fips").n1.sum().reindex(s.index, fill_value=0)
        s.loc[s.index.isin(real.fips[real.n1.isna()]), "flows"] = None
        foreign = [c for c in s.columns if c.startswith("57")]
        log("check_raw", "irs", file=path.name, bom=path.read_bytes()[:3] == b"\xef\xbb\xbf",
            utf8=is_utf8(path), unpadded=unpadded, counties=len(s), suppressed_rows=int(df.n1.isna().sum()),
            duplicate_summary_rows=int(df[other_state > 56].duplicated(["fips", "other"]).sum()),
            us_plus_foreign=mismatch(s, "96000", ["97000", "98000"]),
            same_plus_different=mismatch(s, "97000", ["97001", "97003"]),
            foreign_parts=mismatch(s, "98000", foreign),
            regions=mismatch(s, "59000", ["59001", "59003", "59005", "59007"]),
            flows_plus_other=mismatch(s, "97000", ["flows", "58000", "59000"]),
            not_in_us_atlas=codes(set(df.fips) - ids))


def read_dbx(path):
    data = path.read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    rows = [line.split("|") for line in data.decode("latin-1").splitlines()]
    good = [r for r in rows if len(r) == len(DBX_COLUMNS)]
    return pd.DataFrame(good, columns=DBX_COLUMNS), len(rows) - len(good)


def effective_date(name):
    return pd.Timestamp(2000 + int(name[6:8]), MONTHS[name[4:6]], int(name[2:4]))


def load_zone_files():
    zone_files = {}
    for path in sorted((RAW / "nws").glob("bp*.dbx"), key=lambda p: effective_date(p.name)):
        zones, bad_lines = read_dbx(path)
        keys = set(zones.fips.str[:2] + zones.zone.str.strip().str.zfill(3))
        zone_files[path.name] = (effective_date(path.name), keys)
        log("check_raw", "zone_file", file=path.name, effective=effective_date(path.name).date(),
            gzip=path.read_bytes()[:2] == b"\x1f\x8b", rows=len(zones), bad_lines=bad_lines, zones=len(keys))
    return zone_files


def parse_damage(values):
    parts = values.str.upper().str.extract(r"^\s*(\d*\.?\d*)\s*([HKMB]?)\s*$")
    number = pd.to_numeric(parts[0].replace({"": "0", ".": "0"}), errors="coerce")
    return number * parts[1].map(DAMAGE_UNITS)


def zone_matches(keys, dates, zone_files):
    files = list(zone_files.values())
    effective = pd.DatetimeIndex([d for d, _ in files])
    position = (effective.searchsorted(dates, side="right") - 1).clip(min=0)
    by_date = pd.Series([key in files[p][1] for key, p in zip(keys, position)], index=keys.index)
    any_file = keys.isin(set().union(*(k for _, k in files)))
    current = keys.isin(set().union(*(zone_files[f][1] for f in CURRENT_ZONE_FILES)))
    return current, by_date, any_file


def check_noaa(ids, zone_files):
    cz_types, units, unparsed, other_areas, event_types = [], [], [], [], []
    for path in sorted((RAW / "noaa").glob("StormEvents_details-*.csv.gz")):
        d = pd.read_csv(path, usecols=NOAA_COLUMNS, dtype=str, encoding="latin-1")
        land = pd.to_numeric(d.STATE_FIPS, errors="coerce").between(1, 56)
        key = d.STATE_FIPS.str.zfill(2) + d.CZ_FIPS.str.zfill(3)
        zone = land & (d.CZ_TYPE == "Z")
        county = land & (d.CZ_TYPE == "C")

        values = pd.concat([d.DAMAGE_PROPERTY, d.DAMAGE_CROPS]).dropna().str.strip()
        units.append(values.str[-1:].where(values.str[-1:].str.isalpha(), "digit"))
        unparsed.append(values[parse_damage(values).isna()])
        damage = parse_damage(d.DAMAGE_PROPERTY).fillna(0) + parse_damage(d.DAMAGE_CROPS).fillna(0)

        dates = pd.to_datetime(d.BEGIN_YEARMONTH[zone] + d.BEGIN_DAY[zone].str.zfill(2), format="%Y%m%d")
        current, by_date, any_file = zone_matches(key[zone], dates, zone_files)
        land_damage = damage[land].sum()
        zone_damage = damage[zone]
        worst = zone_damage[~current].groupby(key[zone][~current]).sum().nlargest(3)
        log("check_raw", "noaa_year", year=d.YEAR.iloc[0], rows=len(d),
            blank_property_pct=pct(d.DAMAGE_PROPERTY.isna().mean()),
            other_area_zone_rows=int((~land & (d.CZ_TYPE == "Z")).sum()),
            county_rows_not_in_us_atlas=int((county & ~key.isin(ids)).sum()),
            land_damage_bn=round(land_damage / 1e9, 2),
            unmatched_pct_current_files=pct(zone_damage[~current].sum() / land_damage),
            unmatched_pct_by_date=pct(zone_damage[~by_date].sum() / land_damage),
            unmatched_pct_any_file=pct(zone_damage[~any_file].sum() / land_damage),
            fallback_rows=int((~by_date & any_file).sum()),
            top_unmatched_current=",".join(worst.index) or "none")

        cz_types.append(d.CZ_TYPE)
        event_types.append(d.EVENT_TYPE)
        other_areas.append(d.STATE_FIPS[~land].fillna("blank"))

    log("check_raw", "noaa_cz_type", **pd.concat(cz_types).value_counts().to_dict())
    log("check_raw", "noaa_damage_last_char", **pd.concat(units).value_counts().to_dict())
    log("check_raw", "noaa_damage_unparsed", values=codes(set(pd.concat(unparsed))))
    log("check_raw", "noaa_other_areas", state_fips=codes(set(pd.concat(other_areas))))
    named = {t for types in HAZARD_TYPES.values() for t in types}
    counts = pd.concat(event_types).value_counts()
    for event_type, n in counts[~counts.index.isin(named)].items():
        log("check_raw", "noaa_type_in_other", event_type=f'"{event_type}"', rows=n)
    log("check_raw", "noaa_named_type_unseen", types=codes(f'"{t}"' for t in named - set(counts.index)))


def main():
    check_manifest()
    check_cpi()
    ids = us_atlas_ids()
    check_us_atlas(ids)
    check_census(ids)
    check_irs(ids)
    check_noaa(ids, load_zone_files())


if __name__ == "__main__":
    main()
