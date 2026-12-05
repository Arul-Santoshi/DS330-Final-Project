"""
Derive the county risk table, the risk-level migration matrix and the Tableau extracts.

Reads data/processed/{counties,county_year_population,county_year_migration}.csv and
data/interim/{county_year_damage,migration_flows}.csv.
Writes data/processed/county_risk.csv, data/processed/risk_matrix.csv and
data/processed/tableau/{damage_by_decade,hazard_by_year}.csv.

    py pipeline\\06_derive.py
"""

from pathlib import Path

import pandas as pd

from common import log, write_csv

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"
DECADES = {"1996-2005": (1996, 2005), "2006-2015": (2006, 2015), "2016-2025": (2016, 2025)}


def damage_per_person(damage, population):
    yearly = damage.groupby(["fips", "year"], as_index=False).damage_2025.sum()
    rows = population.merge(yearly, on=["fips", "year"], how="left", validate="one_to_one")
    rows["damage_2025"] = rows.damage_2025.fillna(0)
    rows["damage_pc"] = rows.damage_2025 / rows.population
    return rows


def window_mean(rows, first, last):
    window = rows[rows.year.between(first, last)]
    return window.groupby("fips").damage_pc.mean()


def level_matrix(flows):
    matrix = flows.groupby(["year_pair", "origin_level", "dest_level"], as_index=False).households.sum()
    origin_total = matrix.groupby(["year_pair", "origin_level"]).households.transform("sum")
    matrix["share_of_origin"] = (matrix.households / origin_total).round(4)
    return matrix


def main():
    counties = pd.read_csv(PROCESSED / "counties.csv", dtype=str)
    population = pd.read_csv(PROCESSED / "county_year_population.csv", dtype={"fips": str},
                             usecols=["fips", "year", "population"])
    migration = pd.read_csv(PROCESSED / "county_year_migration.csv", dtype={"fips": str})
    damage = pd.read_csv(INTERIM / "county_year_damage.csv", dtype={"fips": str})
    flows = pd.read_csv(INTERIM / "migration_flows.csv", dtype={"origin_fips": str, "dest_fips": str})

    rows = damage_per_person(damage, population)
    alaska = counties.fips.str.startswith("02")
    decades = []
    for decade, (first, last) in DECADES.items():
        mean = window_mean(rows, first, last)
        years = rows[rows.year.between(first, last)].groupby("fips").size()
        short = sorted(set(years.index[years < 10]) - set(counties.fips[alaska]))
        log("06_derive", "decade", decade=decade, counties=len(mean), fewer_than_10_years=",".join(short) or "none")
        decades.append(pd.DataFrame({"fips": mean.index, "decade": decade, "damage_pc": mean.round(2).values}))
    by_decade = pd.concat(decades)
    # Alaska's 1996-1999 population uses pre-2008 areas, so its early decade is left blank
    by_decade.loc[by_decade.fips.str.startswith("02") & (by_decade.decade == "1996-2005"), "damage_pc"] = None
    by_decade = by_decade.sort_values(["fips", "decade"])

    risk = counties[["fips"]].copy()
    risk["damage_pc_early"] = risk.fips.map(by_decade[by_decade.decade == "1996-2005"].set_index("fips").damage_pc)
    risk["damage_pc_late"] = risk.fips.map(by_decade[by_decade.decade == "2016-2025"].set_index("fips").damage_pc)
    risk["damage_change"] = (risk.damage_pc_late - risk.damage_pc_early).round(2)
    risk["risk_level"] = (pd.qcut(risk.damage_change, 5, labels=False) + 1).astype("Int64")
    risk["net_rate_per_1k_mean"] = risk.fips.map(migration.groupby("fips").net_rate_per_1k.mean()).round(4)
    both = risk.damage_change.notna() & risk.net_rate_per_1k_mean.notna()
    damage_third = pd.qcut(risk.damage_change[both], 3, labels=["1", "2", "3"]).astype(str)
    migration_side = (risk.net_rate_per_1k_mean[both] > 0).map({False: "1", True: "2"})
    risk.loc[both, "bivariate_class"] = damage_third + "-" + migration_side
    cutoffs = risk.groupby("risk_level").damage_change.max().round(2)
    log("06_derive", "risk_levels", counties=int(risk.risk_level.notna().sum()),
        upper_cutoffs=",".join(str(c) for c in cutoffs),
        bivariate_counties=int(both.sum()), no_migration=int(risk.net_rate_per_1k_mean.isna().sum()))

    levels = risk[["fips", "risk_level"]]
    flows = flows.merge(levels.rename(columns={"fips": "origin_fips", "risk_level": "origin_level"}), on="origin_fips")
    flows = flows.merge(levels.rename(columns={"fips": "dest_fips", "risk_level": "dest_level"}), on="dest_fips")
    known = flows.origin_level.notna() & flows.dest_level.notna()
    log("06_derive", "matrix", flows=int(known.sum()), dropped_no_level=int((~known).sum()),
        dropped_households=int(flows.households[~known].sum()))
    matrix = level_matrix(flows[known]).sort_values(["year_pair", "origin_level", "dest_level"])

    damage["state_abbr"] = damage.fips.map(counties.set_index("fips").state_abbr)
    by_hazard = damage.groupby(["state_abbr", "year", "hazard"], as_index=False)[["events", "damage_2025"]].sum()
    by_hazard["damage_2025"] = by_hazard.damage_2025.round(2)
    # whole numbers except where a zone crosses a state line
    by_hazard["events"] = by_hazard.events.round().astype(int)

    shares = matrix.groupby(["year_pair", "origin_level"]).share_of_origin.sum()
    assert risk.fips.is_unique and len(risk) == len(counties)
    assert risk.risk_level[alaska].isna().all() and risk.risk_level[~alaska].notna().all()
    assert ((shares - 1).abs() < 0.001).all() and len(matrix) <= 13 * 25
    assert not by_decade.duplicated(["fips", "decade"]).any() and not by_hazard.state_abbr.isna().any()

    write_csv(risk, PROCESSED / "county_risk.csv")
    write_csv(matrix, PROCESSED / "risk_matrix.csv")
    write_csv(by_decade, PROCESSED / "tableau" / "damage_by_decade.csv")
    write_csv(by_hazard, PROCESSED / "tableau" / "hazard_by_year.csv")
    log("06_derive", "written", county_risk=len(risk), risk_matrix=len(matrix), damage_by_decade=len(by_decade),
        hazard_by_year=len(by_hazard))


if __name__ == "__main__":
    main()
