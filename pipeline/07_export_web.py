"""
Write the JSON files the D3 page loads.

Reads data/processed/{counties,county_risk,county_year_migration,risk_matrix}.csv,
data/interim/migration_flows.csv and data/raw/boundaries/counties-albers-10m.json.
Writes web/data/counties-albers-10m.json, county_summary.json, risk_matrix.json, meta.json
and flows/<fips>.json (one per county).

    py pipeline\\07_export_web.py
"""

import json
from pathlib import Path

import pandas as pd

from common import HAZARD_TYPES, log

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
WEB_DATA = ROOT / "web" / "data"
TOP_PARTNERS = 25
SOURCES = [
    {"name": "NOAA NCEI Storm Events Database", "url": "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"},
    {"name": "IRS SOI county-to-county migration data", "url": "https://www.irs.gov/pub/irs-soi/"},
    {"name": "U.S. Census Bureau county population estimates",
     "url": "https://www2.census.gov/programs-surveys/popest/datasets/"},
    {"name": "BLS CPI-U (FRED series CPIAUCNS)", "url": "https://fred.stlouisfed.org/series/CPIAUCNS"},
    {"name": "NWS zone-county correlation files", "url": "https://www.weather.gov/gis/ZoneCounty"},
    {"name": "us-atlas 3.0.1 county boundaries", "url": "https://github.com/topojson/us-atlas"},
]
# from the IRS migration users guides for each year pair (and the totals in the raw files for 2014-15 and 2016-17)
YEAR_PAIR_NOTES = {
    "2014-15": "Counts are unusually low; the IRS warns that processing changes may affect comparisons",
    "2016-17": "Counts are unusually high; the IRS warns that processing changes may affect comparisons",
    "2019-20": "COVID-19 processing delays, and a new IRS method for counting people",
    "2020-21": "COVID-19 processing delays",
    "2021-22": "COVID-19 processing delays",
    "2022-23": "From this year on the IRS matches about 5% more returns",
}


def write_text(text, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8")
    part.replace(path)


def write_json(data, path):
    write_text(json.dumps(data, separators=(",", ":")), path)


def top_partners(flows, county, partner):
    ranked = flows.sort_values(["year_pair", county, "households", partner], ascending=[True, True, False, True])
    return ranked.groupby(["year_pair", county]).head(TOP_PARTNERS)


def flow_files(flows, fips_list, year_pairs):
    files = {}
    for fips in fips_list:
        files[fips] = {"fips": fips, "year_pairs": {yp: {"out": [], "in": []} for yp in year_pairs}}
    out = top_partners(flows, "origin_fips", "dest_fips")
    for (year_pair, fips), group in out.groupby(["year_pair", "origin_fips"]):
        pairs = zip(group.dest_fips, group.households.tolist())
        files[fips]["year_pairs"][year_pair]["out"] = [[f, h] for f, h in pairs]
    into = top_partners(flows, "dest_fips", "origin_fips")
    for (year_pair, fips), group in into.groupby(["year_pair", "dest_fips"]):
        pairs = zip(group.origin_fips, group.households.tolist())
        files[fips]["year_pairs"][year_pair]["in"] = [[f, h] for f, h in pairs]
    return files


def main():
    counties = pd.read_csv(PROCESSED / "counties.csv", dtype=str)
    risk = pd.read_csv(PROCESSED / "county_risk.csv",
                       dtype={"fips": str, "risk_level": "Int64", "bivariate_class": str})
    matrix = pd.read_csv(PROCESSED / "risk_matrix.csv")
    year_pairs = sorted(pd.read_csv(PROCESSED / "county_year_migration.csv", usecols=["year_pair"]).year_pair.unique())
    flows = pd.read_csv(ROOT / "data" / "interim" / "migration_flows.csv", dtype={"origin_fips": str, "dest_fips": str},
                        usecols=["year_pair", "origin_fips", "dest_fips", "households"])

    topology = (ROOT / "data" / "raw" / "boundaries" / "counties-albers-10m.json").read_text(encoding="utf-8")
    write_text(topology, WEB_DATA / "counties-albers-10m.json")

    summary = counties[["fips", "county_name", "state_abbr"]].merge(risk, on="fips", validate="one_to_one")
    summary = summary.rename(columns={"county_name": "name"}).set_index("fips")
    write_text(summary.to_json(orient="index"), WEB_DATA / "county_summary.json")
    write_text(matrix.to_json(orient="records"), WEB_DATA / "risk_matrix.json")

    damage_third = risk.bivariate_class.str[0]
    write_json({
        "year_pairs": year_pairs,
        "year_pair_notes": YEAR_PAIR_NOTES,
        "hazard_groups": list(HAZARD_TYPES) + ["other"],
        "risk_level_upper": risk.groupby("risk_level").damage_change.max().round(2).tolist(),
        "damage_third_upper": risk.groupby(damage_third).damage_change.max().round(2).tolist(),
        "sources": SOURCES,
    }, WEB_DATA / "meta.json")

    files = flow_files(flows, counties.fips, year_pairs)
    for fips, data in files.items():
        write_json(data, WEB_DATA / "flows" / f"{fips}.json")

    with_flows = len(set(flows.origin_fips) | set(flows.dest_fips))
    sizes = {p.name: p.stat().st_size for p in WEB_DATA.glob("*.json")}
    flow_sizes = [p.stat().st_size for p in (WEB_DATA / "flows").glob("*.json")]
    assert len(flow_sizes) == len(counties) and set(summary.index) == set(counties.fips)
    assert set(YEAR_PAIR_NOTES) <= set(year_pairs)
    for name, size in sorted(sizes.items()):
        log("07_export_web", "written", file=name, kb=round(size / 1024))
    log("07_export_web", "written", file="flows/<fips>.json", files=len(flow_sizes), counties_with_flows=with_flows,
        largest_kb=round(max(flow_sizes) / 1024), total_kb=round(sum(flow_sizes) / 1024))


if __name__ == "__main__":
    main()
