"""
Write the small file for the Tableau charts of migration before and after the four disasters (issue #3).

Reads data/processed/{counties,county_year_migration,county_year_population}.csv.
Writes data/processed/tableau/disaster_migration.csv: for each disaster county and year pair, one row
for the county and one for its whole state. The state rate is the sum of net_people over the state's
counties divided by their summed population in the pair's first year, x 1,000. Moves between
counties of the same state cancel out in that sum.

    py pipeline\\09_disaster_migration.py
"""

from pathlib import Path

import pandas as pd

from common import log, write_csv

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DISASTERS = [
    ("48201", "Hurricane Harvey", "2017-18"),
    ("12005", "Hurricane Michael", "2018-19"),
    ("06007", "Camp Fire", "2018-19"),
    ("12071", "Hurricane Ian", "2022-23"),
]
# same wording as YEAR_PAIR_NOTES in 07_export_web.py
YEAR_PAIR_NOTES = {
    "2014-15": "Counts are unusually low; the IRS warns that processing changes may affect comparisons",
    "2016-17": "Counts are unusually high; the IRS warns that processing changes may affect comparisons",
    "2019-20": "COVID-19 processing delays, and a new IRS method for counting people",
    "2020-21": "COVID-19 processing delays",
    "2021-22": "COVID-19 processing delays",
    "2022-23": "From this year on the IRS matches about 5% more returns",
}


def main():
    counties = pd.read_csv(PROCESSED / "counties.csv", dtype={"fips": str, "state_fips": str})
    migration = pd.read_csv(PROCESSED / "county_year_migration.csv", dtype={"fips": str})
    population = pd.read_csv(PROCESSED / "county_year_population.csv", dtype={"fips": str},
                             usecols=["fips", "year", "population"])

    migration["year"] = migration.year_pair.str[:4].astype(int)
    migration = migration.merge(population, on=["fips", "year"], how="left")
    migration = migration.merge(counties[["fips", "state_abbr", "county_name"]], on="fips", how="left")
    assert migration.population.notna().all()

    per_state = counties.groupby("state_abbr").fips.nunique()
    reported = migration.groupby(["state_abbr", "year_pair"]).fips.nunique()

    rows = []
    for fips, disaster, disaster_pair in DISASTERS:
        county = counties.set_index("fips").loc[fips]
        state = county.state_abbr
        panel = f"{county.county_name}, {state} ({disaster})"
        missing = (per_state[state] - reported.loc[state]).loc[lambda s: s > 0]
        if len(missing):
            log("09_disaster_migration", "state_counties_missing", state=state, by_pair={k: int(v) for k, v in missing.items()})

        own = migration[migration.fips == fips]
        for row in own.itertuples():
            rows.append(dict(panel=panel, disaster=disaster, disaster_year_pair=disaster_pair, line="County",
                             series=f"{county.county_name} County", year_pair=row.year_pair,
                             net_people=row.net_people, population=row.population,
                             net_rate_per_1k=round(row.net_rate_per_1k, 2)))

        sums = migration[migration.state_abbr == state].groupby("year_pair")[["net_people", "population"]].sum()
        for pair, row in sums.iterrows():
            rows.append(dict(panel=panel, disaster=disaster, disaster_year_pair=disaster_pair, line="State",
                             series=f"{state} statewide", year_pair=pair,
                             net_people=row.net_people, population=row.population,
                             net_rate_per_1k=round(row.net_people / row.population * 1000, 2)))

    out = pd.DataFrame(rows)
    out.insert(1, "fips", out.panel.map({p: f for p, f in zip(out.panel.unique(), [d[0] for d in DISASTERS])}))
    out[["net_people", "population"]] = out[["net_people", "population"]].astype(int)
    out["is_disaster_year"] = out.year_pair == out.disaster_year_pair
    out["irs_note"] = out.year_pair.map(YEAR_PAIR_NOTES).fillna("")
    assert not out.duplicated(["fips", "line", "year_pair"]).any()
    write_csv(out, PROCESSED / "tableau" / "disaster_migration.csv")
    log("09_disaster_migration", "written", rows=len(out), panels=out.panel.nunique())


if __name__ == "__main__":
    main()
