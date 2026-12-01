"""
Build county population by year (1996-2025) and the annual CPI used to put damage in 2025 dollars.

Reads data/raw/census/*, data/raw/cpi/CPIAUCNS.csv, data/processed/counties.csv and
data/interim/fips_crosswalk.csv.
Writes data/processed/county_year_population.csv and data/processed/cpi_annual.csv.

    py pipeline\\03_population_cpi.py
"""

import re
from pathlib import Path

import pandas as pd

from common import log, write_csv

ROOT = Path(__file__).resolve().parents[1]
CENSUS = ROOT / "data" / "raw" / "census"
FIRST_YEAR, LAST_YEAR = 1996, 2025
SEAMS = [1999, 2009, 2019]


def read_1990s(path, years):
    lines = path.read_text(encoding="latin-1").splitlines()
    rows = pd.DataFrame([line.split() for line in lines if re.match(r"\d{4} \d{5} ", line)])
    pop = pd.DataFrame({
        "fips": rows[1],
        "year": rows[0].astype(int),
        "population": rows.iloc[:, 2:10].astype(int).sum(axis=1),
        "source_vintage": path.stem,
    })
    return pop[pop.year.isin(years)]


def read_estimates(path, years, sumlev=50):
    df = pd.read_csv(path, encoding="latin-1", dtype=str)
    df = df[df.SUMLEV.astype(int) == sumlev]
    df = df.assign(fips=df.STATE.str.zfill(2) + df.COUNTY.str.zfill(3))
    long = df.melt(id_vars="fips", value_vars=[f"POPESTIMATE{y}" for y in years],
                   var_name="year", value_name="population")
    return long.assign(year=long.year.str[-4:].astype(int), population=long.population.astype(int),
                       source_vintage=path.stem)


def harmonize(pop, crosswalk):
    pop = pop.assign(fips=pop.fips.replace(crosswalk))
    return pop.groupby(["fips", "year", "source_vintage"], as_index=False).population.sum()


def connecticut(base_2020, state_totals):
    totals = state_totals.set_index("year").population
    return pd.concat([
        base_2020.assign(year=year, population=(base_2020.population * rate).round().astype(int),
                         source_vintage="ct_2020_scaled")
        for year, rate in (totals / totals[2020]).items()
    ])


def cpi_annual(path):
    cpi = pd.read_csv(path, parse_dates=["observation_date"])
    # October 2025 was never published (2025 shutdown), so 2025 averages 11 months, as BLS does
    annual = cpi.groupby(cpi.observation_date.dt.year.rename("year")).CPIAUCNS.agg(cpi_u="mean", months="count")
    annual = annual.loc[FIRST_YEAR:LAST_YEAR]
    annual["factor_to_2025"] = (annual.cpi_u[LAST_YEAR] / annual.cpi_u).round(6)
    annual["cpi_u"] = annual.cpi_u.round(3)
    return annual.reset_index()


def main():
    counties = pd.read_csv(ROOT / "data" / "processed" / "counties.csv", dtype=str)
    ids = set(counties.fips)
    crosswalk = pd.read_csv(ROOT / "data" / "interim" / "fips_crosswalk.csv", dtype=str)
    crosswalk = dict(zip(crosswalk.old_fips, crosswalk.fips))

    v2020 = read_estimates(CENSUS / "co-est2020-alldata.csv", range(2010, 2021))
    ct_totals = read_estimates(CENSUS / "co-est2025-alldata.csv", range(2020, 2026), sumlev=40)
    parts = [
        read_1990s(CENSUS / "co-99-10.txt", range(FIRST_YEAR, 2000)),
        read_estimates(CENSUS / "co-est00int-tot.csv", range(2000, 2010)),
        v2020[v2020.year < 2020],
        read_estimates(CENSUS / "co-est2025-alldata.csv", range(2020, 2026)),
        connecticut(v2020[v2020.fips.str.startswith("09") & (v2020.year == 2020)],
                    ct_totals[ct_totals.fips == "09000"]),
    ]

    kept = []
    for part in parts:
        part = harmonize(part, crosswalk)
        unknown = ~part.fips.isin(ids)
        log("03_population_cpi", "loaded", source=part.source_vintage.iloc[0],
            years=f"{part.year.min()}-{part.year.max()}", rows=len(part), dropped_rows=int(unknown.sum()),
            dropped_codes=",".join(sorted(set(part.fips[unknown]))) or "none")
        kept.append(part[~unknown])
    pop = pd.concat(kept).sort_values(["fips", "year"])[["fips", "year", "population", "source_vintage"]]

    grid = pd.MultiIndex.from_product([sorted(ids), range(FIRST_YEAR, LAST_YEAR + 1)], names=["fips", "year"])
    missing = grid.difference(pd.MultiIndex.from_frame(pop[["fips", "year"]])).to_frame(index=False)
    for year, gap in missing.groupby("year"):
        log("03_population_cpi", "no_population", year=year, counties=len(gap), fips=",".join(gap.fips))
    for year in SEAMS:
        wide = pop[pop.year.isin([year, year + 1])].pivot(index="fips", columns="year", values="population").dropna()
        change = wide[year + 1] / wide[year] - 1
        national = wide[year + 1].sum() / wide[year].sum() - 1
        log("03_population_cpi", "seam", years=f"{year}-{year + 1}", national_change_pct=round(national * 100, 2),
            counties_over_5pct=int((change.abs() > 0.05).sum()))

    cpi = cpi_annual(ROOT / "data" / "raw" / "cpi" / "CPIAUCNS.csv")
    log("03_population_cpi", "cpi", years=f"{cpi.year.min()}-{cpi.year.max()}", cpi_2025=cpi.cpi_u.iloc[-1],
        months_2025=cpi.months.iloc[-1], factor_1996=cpi.factor_to_2025.iloc[0])

    assert not pop.duplicated(["fips", "year"]).any() and set(pop.fips) <= ids and (pop.population > 0).all()
    assert missing.year.lt(2000).all() and (missing.fips.str[:2].eq("02") | missing.fips.eq("08014")).all()
    assert list(cpi.year) == list(range(FIRST_YEAR, LAST_YEAR + 1)) and cpi.factor_to_2025.iloc[-1] == 1
    assert cpi.months.iloc[:-1].eq(12).all()

    write_csv(pop, ROOT / "data" / "processed" / "county_year_population.csv")
    write_csv(cpi, ROOT / "data" / "processed" / "cpi_annual.csv")
    log("03_population_cpi", "written", population_rows=len(pop), counties=pop.fips.nunique(), cpi_rows=len(cpi))


if __name__ == "__main__":
    main()
