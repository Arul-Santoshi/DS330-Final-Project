"""
Build county-to-county migration flows and yearly migration totals per county from the IRS files
(2011-12 to 2023-24).

Reads data/raw/irs/countyinflowYYZZ.csv and countyoutflowYYZZ.csv, data/processed/counties.csv,
data/processed/county_year_population.csv and data/interim/fips_crosswalk.csv.
Writes data/interim/migration_flows.csv (too large to commit) and data/processed/county_year_migration.csv.

    py pipeline\\05_migration.py
"""

from pathlib import Path

import pandas as pd

from common import log, write_csv

ROOT = Path(__file__).resolve().parents[1]
IRS = ROOT / "data" / "raw" / "irs"
PROCESSED = ROOT / "data" / "processed"
MIN_HOUSEHOLDS = 20
COUNTS = ["households", "people", "agi_thousands"]
TOTALS = ["in_households", "out_households", "in_people", "out_people"]


def read_irs(path):
    try:
        df = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(path, dtype=str, encoding="latin-1")
    counts = df[["n1", "n2", "agi"]].apply(pd.to_numeric)
    # -1 marks a suppressed value; other negative AGI values are real losses
    counts = counts.mask(counts == -1)
    return pd.DataFrame({
        "origin": df.y1_statefips.str.zfill(2) + df.y1_countyfips.str.zfill(3),
        "dest": df.y2_statefips.str.zfill(2) + df.y2_countyfips.str.zfill(3),
        "households": counts.n1,
        "people": counts.n2,
        "agi_thousands": counts.agi,
    })


def county_to_county(rows):
    real_origin = (rows.origin.str[:2].astype(int) <= 56) & (rows.origin.str[2:] != "000")
    real_dest = (rows.dest.str[:2].astype(int) <= 56) & (rows.dest.str[2:] != "000")
    return rows[real_origin & real_dest & (rows.origin != rows.dest)]


def county_totals(inflow, outflow):
    into = inflow[(inflow.origin == "97000") & (inflow.dest.str[2:] != "000")]
    out = outflow[(outflow.dest == "97000") & (outflow.origin.str[2:] != "000")]
    into = into.rename(columns={"dest": "fips", "households": "in_households", "people": "in_people"})
    out = out.rename(columns={"origin": "fips", "households": "out_households", "people": "out_people"})
    return into[["fips", "in_households", "in_people"]].merge(
        out[["fips", "out_households", "out_people"]], on="fips", how="outer", validate="one_to_one")


def main():
    ids = set(pd.read_csv(PROCESSED / "counties.csv", dtype=str).fips)
    crosswalk = pd.read_csv(ROOT / "data" / "interim" / "fips_crosswalk.csv", dtype=str)
    crosswalk = dict(zip(crosswalk.old_fips, crosswalk.fips))
    population = pd.read_csv(PROCESSED / "county_year_population.csv", dtype={"fips": str},
                             usecols=["fips", "year", "population"])

    all_flows, all_totals = [], []
    for out_path in sorted(IRS.glob("countyoutflow*.csv")):
        pair = out_path.stem[-4:]
        year = 2000 + int(pair[:2])
        year_pair = f"{year}-{pair[2:]}"
        inflow = read_irs(IRS / f"countyinflow{pair}.csv")
        outflow = read_irs(out_path)
        # the 2013-14 files print about 1,000 rows twice
        copies = int(inflow.duplicated().sum() + outflow.duplicated().sum())
        inflow, outflow = inflow.drop_duplicates(), outflow.drop_duplicates()

        flows = county_to_county(outflow)
        check = flows.merge(county_to_county(inflow), on=["origin", "dest"], how="outer", suffixes=("", "_in"),
                            indicator=True)
        assert (check._merge == "both").all() and not flows.duplicated(["origin", "dest"]).any()
        differs = (check.households != check.households_in) | (check.people != check.people_in)
        small = flows.households < MIN_HOUSEHOLDS
        flows = flows[~small]
        flows = flows.assign(origin=flows.origin.replace(crosswalk), dest=flows.dest.replace(crosswalk))
        flows = flows.groupby(["origin", "dest"], as_index=False)[COUNTS].sum(min_count=1)
        internal = flows.origin == flows.dest
        unknown = ~internal & ~(flows.origin.isin(ids) & flows.dest.isin(ids))
        all_flows.append(flows[~internal & ~unknown].assign(year_pair=year_pair))
        log("05_migration", "flows", year_pair=year_pair, duplicate_rows=copies, in_out_differ=int(differs.sum()),
            dropped_under_20=int(small.sum()), dropped_internal=int(internal.sum()),
            dropped_unknown_county=int(unknown.sum()), flows=int((~internal & ~unknown).sum()))

        totals = county_totals(inflow, outflow)
        # a suppressed part of a merged county would be summed as zero
        assert totals[totals.fips.isin(crosswalk)][TOTALS].notna().all().all()
        totals["fips"] = totals.fips.replace(crosswalk)
        totals = totals.groupby("fips", as_index=False)[TOTALS].sum(min_count=1)
        unknown = ~totals.fips.isin(ids)
        all_totals.append(totals[~unknown].assign(year_pair=year_pair, year=year))
        log("05_migration", "totals", year_pair=year_pair, counties=int((~unknown).sum()),
            suppressed=int(totals[~unknown][TOTALS].isna().any(axis=1).sum()),
            dropped_codes=",".join(sorted(totals.fips[unknown])) or "none",
            no_data=",".join(sorted(ids - set(totals.fips))) or "none")

    flows = pd.concat(all_flows).rename(columns={"origin": "origin_fips", "dest": "dest_fips"})
    flows = flows.sort_values(["year_pair", "origin_fips", "dest_fips"])
    flows = flows[["year_pair", "origin_fips", "dest_fips"] + COUNTS].astype({c: "Int64" for c in COUNTS})

    migration = pd.concat(all_totals).merge(population, on=["fips", "year"], how="left", validate="many_to_one")
    migration["net_people"] = migration.in_people - migration.out_people
    migration["net_rate_per_1k"] = (1000 * migration.net_people / migration.population).round(4)
    migration = migration.sort_values(["fips", "year_pair"])
    migration = migration[["fips", "year_pair"] + TOTALS + ["net_people", "net_rate_per_1k"]]
    migration = migration.astype({c: "Int64" for c in TOTALS + ["net_people"]})

    assert not flows.duplicated(["year_pair", "origin_fips", "dest_fips"]).any()
    assert set(flows.origin_fips) <= ids and set(flows.dest_fips) <= ids
    assert (flows.households >= MIN_HOUSEHOLDS).all()
    assert not migration.duplicated(["fips", "year_pair"]).any() and set(migration.fips) <= ids
    assert (migration.net_rate_per_1k.isna() == migration.net_people.isna()).all()

    write_csv(flows, ROOT / "data" / "interim" / "migration_flows.csv")
    write_csv(migration, PROCESSED / "county_year_migration.csv")
    log("05_migration", "written", flows=len(flows), county_rows=len(migration),
        counties=migration.fips.nunique(), year_pairs=migration.year_pair.nunique())


if __name__ == "__main__":
    main()
