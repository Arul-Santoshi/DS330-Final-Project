"""
Check the pipeline outputs and write the numbers the report cites.

Reads data/raw/noaa (again, for the office, tornado scale and deaths columns), data/interim/*.csv,
data/processed/*.csv (with tableau/) and web/data/*.json.
Writes report/validation.md. Broken invariants (null or duplicate keys, unknown FIPS, web files out of step
with the tables) stop the script; everything else goes in the report for a person to judge.

    py pipeline\\08_validate.py
"""

import importlib
import json
from pathlib import Path

import pandas as pd

from common import STATE_FIPS, log

storms = importlib.import_module("04_storms")

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"
WEB_DATA = ROOT / "web" / "data"
NOAA_COLUMNS = storms.COLUMNS + ["WFO", "TOR_F_SCALE", "DEATHS_DIRECT"]
TABLES = {
    "processed/counties.csv": ["fips"],
    "processed/county_year_population.csv": ["fips", "year"],
    "processed/cpi_annual.csv": ["year"],
    "interim/county_year_damage.csv": ["fips", "year", "hazard"],
    "interim/migration_flows.csv": ["year_pair", "origin_fips", "dest_fips"],
    "processed/county_year_migration.csv": ["fips", "year_pair"],
    "processed/county_risk.csv": ["fips"],
    "processed/risk_matrix.csv": ["year_pair", "origin_level", "dest_level"],
    "processed/tableau/damage_by_decade.csv": ["fips", "decade"],
    "processed/tableau/hazard_by_year.csv": ["state_abbr", "year", "hazard"],
    "processed/tableau/disaster_migration.csv": ["fips", "line", "year_pair"],
}
LOW_REPORTING = 0.03
BIG_RECORD = 1e9
FLAGGED_PAIRS = ["2014-15", "2016-17"]
SPOT_CHECKS = [("Harvey", "48201", 2017), ("Michael", "12005", 2018), ("Camp Fire", "06007", 2018),
               ("Ian", "12071", 2022), ("Katrina", "22071", 2005), ("Katrina", "28047", 2005)]


def md_table(df):
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(value) for value in row) + " |")
    return "\n".join(lines)


def pct(share):
    return "" if pd.isna(share) else f"{100 * share:.1f}%"


def count(n):
    return f"{n:,.0f}"


def neighbor_mean(table):
    both = (table.shift(1) + table.shift(-1)) / 2
    return both.fillna(table.shift(1)).fillna(table.shift(-1))


def load_noaa(crosswalk):
    frames = []
    for path in storms.newest_files(ROOT / "data" / "raw" / "noaa"):
        raw = pd.read_csv(path, usecols=NOAA_COLUMNS, dtype=str, encoding="latin-1").rename(columns=str.lower)
        events = storms.clean_events(raw)
        events["wfo"] = raw.wfo.str.upper()
        events["tor_f_scale"] = raw.tor_f_scale
        events["deaths"] = pd.to_numeric(raw.deaths_direct, errors="coerce").fillna(0)
        land = (events.cz_type != "M") & events.state_fips.isin(STATE_FIPS.values())
        frames.append(events[land])
    events = pd.concat(frames, ignore_index=True)
    events["damage"] = events.damage_property.fillna(0) + events.damage_crops.fillna(0)
    events["has_damage"] = events.damage > 0
    events["fips"] = events.key.map(crosswalk).fillna(events.key).where(events.cz_type == "C")
    log("08_validate", "noaa_loaded", events=len(events))
    return events


def check_tables(ids):
    rows = []
    for name, key in TABLES.items():
        table = pd.read_csv(ROOT / "data" / name, dtype=str)
        unknown = sum(int((~table[c].isin(ids)).sum()) for c in ["fips", "origin_fips", "dest_fips"] if c in table)
        rows.append({"table": name, "rows": count(len(table)), "null keys": int(table[key].isna().any(axis=1).sum()),
                     "duplicate keys": int(table.duplicated(key).sum()), "unknown fips": unknown})
    result = pd.DataFrame(rows)
    assert (result[["null keys", "duplicate keys", "unknown fips"]] == 0).all().all()
    return "## Tables\n\nEvery key is unique and filled, and every FIPS is one of the 3,142 counties.\n\n" + md_table(result)


def check_population_cpi(population, cpi):
    wide = population.pivot(index="fips", columns="year", values="population")
    jumps = ((wide / wide.shift(axis=1) - 1).abs() > 0.05).sum()
    totals = wide.sum()
    table = pd.DataFrame({
        "year": totals.index,
        "population": [count(t) for t in totals],
        "counties changing over 5% from the year before": [""] + [int(j) for j in jumps.iloc[1:]],
    })
    factor_2025 = cpi.set_index("year").factor_to_2025[2025]
    short_years = cpi[cpi.months != 12]
    assert abs(factor_2025 - 1) < 1e-9
    log("08_validate", "population", seam_1999_2000=int(jumps[2000]), seam_2009_2010=int(jumps[2010]),
        seam_2019_2020=int(jumps[2020]))
    return ("## Population and CPI\n\n"
            "The jumps at 2000 and 2020 are where one Census file ends and the next begins (a stated limitation).\n\n"
            + md_table(table)
            + f"\n\nCPI: the 2025 factor is {factor_2025:.3f}. Years without 12 months: "
            + ", ".join(f"{y} ({m} months)" for y, m in zip(short_years.year, short_years.months)) + ".")


def check_damage(damage, events, zone):
    by_year = damage.groupby("year")[["events", "blank_damage_events", "damage_2025"]].sum()
    land = events.groupby("year").damage.sum()
    zone_by_year = zone.groupby("year").agg(zone_events=("event_id", "size"), unmatched=("unmatched", "sum"),
                                            fallback=("fallback", "sum")).reindex(by_year.index, fill_value=0)
    unmatched_damage = zone[zone.unmatched].groupby("year").damage.sum().reindex(by_year.index, fill_value=0)
    table = pd.DataFrame({
        "year": by_year.index,
        "events kept": [count(e) for e in by_year.events],
        "no damage given": [pct(s) for s in by_year.blank_damage_events / by_year.events],
        "damage, 2025 $bn": [f"{d / 1e9:.2f}" for d in by_year.damage_2025],
        "zone events": [count(z) for z in zone_by_year.zone_events],
        "zone events with no county": [count(u) for u in zone_by_year.unmatched],
        "their share of damage": [pct(s) for s in unmatched_damage / land],
        "matched with another year's zone file": [count(f) for f in zone_by_year.fallback],
    })
    return ("## Storm damage by year\n\n"
            "Events are counted once even when a zone event is split across counties. \"No damage given\" means "
            "both damage fields are blank.\n\n" + md_table(table))


def check_big_records(zone, zone_county, population, names):
    big = zone[~zone.unmatched & (zone.damage >= BIG_RECORD)].set_index("event_id")
    pairs = big.reset_index().drop(columns="fips").merge(zone_county[["zone", "effective_date", "fips"]],
                                                         on=["zone", "effective_date"])
    split = storms.split_weights(pairs[["event_id", "year", "fips"]], population)
    split["damage"] = split.weight * split.event_id.map(big.damage)
    counties_per_event = split.groupby("event_id").size()
    spread = split[split.event_id.map(counties_per_event) > 1]
    rows = []
    for event_id, group in spread.groupby("event_id"):
        top = group.sort_values("damage", ascending=False).head(3)
        rows.append({
            "event id": event_id, "year": big.year[event_id], "type": big.event_type[event_id],
            "zone": big.zone[event_id], "damage $bn (nominal)": f"{big.damage[event_id] / 1e9:.2f}",
            "counties": len(group),
            "largest shares": ", ".join(f"{names[f]} ${d / 1e9:.2f}bn" for f, d in zip(top.fips, top.damage)),
        })
    table = pd.DataFrame(rows).sort_values(["year", "event id"])
    spread_damage = big.damage[table["event id"]].sum()
    log("08_validate", "big_zone_records", records=len(big), spread=len(table), spread_bn=round(spread_damage / 1e9, 2))
    return ("## Zone records of $1bn or more spread over several counties\n\n"
            f"{len(big)} zone records carry $1bn or more; {int((counties_per_event == 1).sum())} cover a single "
            f"county, so the population split does not move their damage. The {len(table)} below "
            f"(${spread_damage / 1e9:.2f}bn) are split across their zone's counties by population, even when the "
            "damage happened mostly in one county (decided 2026-12-03: keep the split, state it as a limitation)."
            "\n\n" + md_table(table))


def check_offices(events, risk):
    early = events[events.year.between(1996, 2005)].groupby("wfo").has_damage.agg(["size", "mean"])
    late = events[events.year.between(2016, 2025)].groupby("wfo").has_damage.agg(["size", "mean"])
    offices = late.join(early, lsuffix="_late", rsuffix="_early", how="left")
    low = offices[offices.mean_late < LOW_REPORTING].sort_values("mean_late")
    low_table = pd.DataFrame({
        "office": low.index,
        "1996-2005 events": [count(n) for n in low.size_early.fillna(0)],
        "1996-2005 with damage": [pct(s) for s in low.mean_early],
        "2016-2025 events": [count(n) for n in low.size_late],
        "2016-2025 with damage": [pct(s) for s in low.mean_late],
    })

    county_events = events[(events.cz_type == "C") & events.year.between(2016, 2025) & events.fips.notna()]
    office_counts = county_events.groupby(["fips", "wfo"]).size().reset_index(name="events")
    office_counts = office_counts.sort_values(["fips", "events", "wfo"], ascending=[True, False, True])
    main_office = office_counts.drop_duplicates("fips").set_index("fips").wfo
    leveled = risk[risk.risk_level.notna()].copy()
    leveled["low_office"] = leveled.fips.map(main_office).isin(low.index)
    shares = leveled.groupby("low_office").risk_level.value_counts(normalize=True).unstack().reindex(columns=range(1, 6))
    level_table = pd.DataFrame({
        "risk level": range(1, 6),
        f"counties of low-reporting offices ({int(leveled.low_office.sum())})": [pct(s) for s in shares.loc[True]],
        f"other counties ({int((~leveled.low_office).sum())})": [pct(s) for s in shares.loc[False]],
    })

    near_zero = risk[risk.damage_pc_late <= 0.05]
    near_events = county_events[county_events.fips.isin(near_zero.fips)]
    other_events = county_events[~county_events.fips.isin(near_zero.fips)]
    states = near_zero.fips.str[:2].map({v: k for k, v in STATE_FIPS.items()}).value_counts().head(5)
    near_levels = near_zero.risk_level.value_counts().reindex(range(1, 6), fill_value=0)

    bmx = events[events.wfo == "BMX"].groupby("year").has_damage.mean()
    # Birmingham AL is the clearest case, so it gets its own lines
    tornadoes = events[(events.wfo == "BMX") & (events.event_type == "Tornado") & (events.year >= 2012)
                       & events.tor_f_scale.isin(["EF2", "EF3", "EF4", "EF5"])]
    log("08_validate", "offices", low_reporting=len(low), low_office_counties=int(leveled.low_office.sum()),
        near_zero_counties=len(near_zero), bmx_ef2_tornadoes=len(tornadoes))
    return ("## Offices that rarely enter damage\n\n"
            f"An office counts as low-reporting when fewer than {pct(LOW_REPORTING)} of its 2016-2025 events "
            "carry any damage. Some always entered little; others (a high 1996-2005 share) stopped. "
            "Decided 2026-12-03: no data change, state it as a limitation.\n\n"
            + md_table(low_table)
            + "\n\nA county's office is the one that entered most of its county-type events in 2016-2025. "
            "Share of counties at each risk level:\n\n" + md_table(level_table)
            + f"\n\n{len(near_zero)} counties average $0.05 or less of damage per person a year in 2016-2025 "
            f"({int(near_zero.risk_level.notna().sum())} outside Alaska). Most common states: "
            + ", ".join(f"{s} {n}" for s, n in states.items())
            + f". {int(near_zero.fips.map(main_office).isin(low.index).sum())} are served mainly by a low-reporting "
            f"office. {pct(near_events.has_damage.mean())} of their 2016-2025 county-type events carry damage, "
            f"against {pct(other_events.has_damage.mean())} in other counties. Their risk levels 1 to 5: "
            + ", ".join(str(n) for n in near_levels) + ".\n\n"
            + "Birmingham, AL (BMX), share of events with damage by year: "
            + ", ".join(f"{y} {pct(s)}" for y, s in bmx.items())
            + f". EF2 or stronger tornadoes from BMX in 2012-2025: {len(tornadoes)}, of which "
            f"{int(tornadoes.has_damage.sum())} carry damage; {int(tornadoes.deaths.sum())} direct deaths.")


def check_migration(migration, flows, risk):
    totals = migration.groupby("year_pair").in_households.sum()
    by_state = migration.groupby([migration.year_pair, migration.fips.str[:2]]).in_households.sum(min_count=1).unstack()
    state_ratio = by_state / neighbor_mean(by_state)
    flow_counts = flows.groupby("year_pair").size()
    net_size = migration.net_rate_per_1k.abs().groupby(migration.year_pair).median()
    table = pd.DataFrame({
        "year pair": totals.index,
        "households moved in": [count(t) for t in totals],
        "against neighbor pairs": [f"{r:.2f}" for r in totals / neighbor_mean(totals)],
        "state range": [f"{lo:.2f} to {hi:.2f}" for lo, hi in zip(state_ratio.min(axis=1), state_ratio.max(axis=1))],
        "flows of 20+": [count(n) for n in flow_counts],
        "median size of net rate per 1,000": [f"{s:.2f}" for s in net_size],
    })

    classed = risk[risk.bivariate_class.notna()].fips
    mean_all = migration.groupby("fips").net_rate_per_1k.mean()
    mean_without = migration[~migration.year_pair.isin(FLAGGED_PAIRS)].groupby("fips").net_rate_per_1k.mean()
    flips = ((mean_all > 0) != (mean_without > 0)).loc[classed]
    log("08_validate", "migration", flagged_pairs=",".join(FLAGGED_PAIRS), flips=int(flips.sum()))
    return ("## Migration by year pair\n\n"
            "\"Against neighbor pairs\" divides a year pair's total by the mean of the pairs before and after it; "
            "the state range does the same per state. Decided 2026-12-03: flag 2014-15 and 2016-17 and keep them "
            "in the averages.\n\n" + md_table(table)
            + f"\n\nLeaving {' and '.join(FLAGGED_PAIRS)} out of the mean net rate would move {int(flips.sum())} of "
            f"{len(classed):,} counties between losing and gaining people on the bivariate map.")


def check_derived(risk, matrix):
    levels = risk.groupby("risk_level").damage_change.agg(["size", "max"])
    classes = risk.bivariate_class.value_counts().sort_index()
    shares = matrix.groupby(["year_pair", "origin_level"]).share_of_origin.sum()
    assert ((shares - 1).abs() < 0.001).all()
    assert levels["size"].max() - levels["size"].min() <= 1

    matrix = matrix.assign(direction="same")
    matrix.loc[matrix.dest_level > matrix.origin_level, "direction"] = "higher"
    matrix.loc[matrix.dest_level < matrix.origin_level, "direction"] = "lower"
    moves = matrix.groupby(["year_pair", "direction"]).households.sum().unstack()
    moves_share = moves.div(moves.sum(axis=1), axis=0)
    level_table = pd.DataFrame({"risk level": levels.index, "counties": levels["size"].values,
                                "highest damage change ($ per person a year)": [f"{m:.2f}" for m in levels["max"]]})
    class_table = pd.DataFrame({"class": classes.index, "counties": classes.values})
    move_table = pd.DataFrame({
        "year pair": moves.index,
        "households": [count(t) for t in moves.sum(axis=1)],
        "to a higher level": [pct(s) for s in moves_share.higher],
        "to a lower level": [pct(s) for s in moves_share.lower],
        "within the same level": [pct(s) for s in moves_share.same],
    })
    log("08_validate", "matrix", higher_min=pct(moves_share.higher.min()), higher_max=pct(moves_share.higher.max()),
        lower_min=pct(moves_share.lower.min()), lower_max=pct(moves_share.lower.max()))
    return ("## Risk levels, bivariate classes and the matrix\n\n"
            f"{int(risk.risk_level.isna().sum())} counties have no risk level (Alaska).\n\n" + md_table(level_table)
            + f"\n\n{int(risk.bivariate_class.isna().sum())} counties have no bivariate class (no damage change or "
            "no IRS migration totals).\n\n" + md_table(class_table)
            + "\n\nMoves between counties with a risk level, by direction:\n\n" + md_table(move_table))


def check_spots(damage, risk, names):
    levels = risk.set_index("fips").risk_level
    rows = []
    for disaster, fips, year in SPOT_CHECKS:
        county = damage[(damage.fips == fips) & (damage.year == year)]
        rows.append({
            "disaster": disaster, "county": names[fips], "year": year,
            "damage $bn (nominal)": f"{county.damage_nominal.sum() / 1e9:.2f}",
            "damage $bn (2025)": f"{county.damage_2025.sum() / 1e9:.2f}",
            "largest hazard": county.sort_values("damage_2025").hazard.iloc[-1],
            "risk level": levels[fips],
        })
    return ("## Disaster spot checks\n\n"
            "NOAA damage for each county in its disaster year, all hazards. Published totals are not compared "
            "yet.\n\n" + md_table(pd.DataFrame(rows)))


def check_web(counties, risk, matrix):
    summary = json.loads((WEB_DATA / "county_summary.json").read_text(encoding="utf-8"))
    web_matrix = pd.DataFrame(json.loads((WEB_DATA / "risk_matrix.json").read_text(encoding="utf-8")))
    meta = json.loads((WEB_DATA / "meta.json").read_text(encoding="utf-8"))
    flow_files = list((WEB_DATA / "flows").glob("*.json"))
    web_levels = pd.Series({fips: county["risk_level"] for fips, county in summary.items()})
    keys = ["year_pair", "origin_level", "dest_level"]
    assert set(summary) == set(counties.fips) and len(flow_files) == len(counties)
    assert web_levels[risk.fips].fillna(0).astype(int).tolist() == risk.risk_level.fillna(0).astype(int).tolist()
    assert web_matrix.sort_values(keys).households.tolist() == matrix.sort_values(keys).households.tolist()
    assert meta["risk_level_upper"] == risk.groupby("risk_level").damage_change.max().round(2).tolist()
    assert set(meta["year_pair_notes"]) <= set(meta["year_pairs"])
    return (f"## Web files\n\ncounty_summary.json has all {len(summary):,} counties and matches county_risk.csv; "
            f"risk_matrix.json matches risk_matrix.csv; meta.json cutoffs recompute; {len(flow_files):,} flow files.")


def main():
    counties = pd.read_csv(PROCESSED / "counties.csv", dtype=str)
    names = dict(zip(counties.fips, counties.county_name + ", " + counties.state_abbr))
    crosswalk = pd.read_csv(INTERIM / "fips_crosswalk.csv", dtype=str)
    zone_county = pd.read_csv(INTERIM / "zone_county.csv", dtype={"zone": str, "fips": str},
                              parse_dates=["effective_date"])
    population = pd.read_csv(PROCESSED / "county_year_population.csv", dtype={"fips": str},
                             usecols=["fips", "year", "population"])
    cpi = pd.read_csv(PROCESSED / "cpi_annual.csv")
    damage = pd.read_csv(INTERIM / "county_year_damage.csv", dtype={"fips": str})
    migration = pd.read_csv(PROCESSED / "county_year_migration.csv", dtype={"fips": str})
    flows = pd.read_csv(INTERIM / "migration_flows.csv", usecols=["year_pair", "origin_fips", "dest_fips"], dtype=str)
    risk = pd.read_csv(PROCESSED / "county_risk.csv",
                       dtype={"fips": str, "risk_level": "Int64", "bivariate_class": str})
    matrix = pd.read_csv(PROCESSED / "risk_matrix.csv")

    events = load_noaa(dict(zip(crosswalk.old_fips, crosswalk.fips)))
    zone = storms.match_zones(events[events.cz_type == "Z"], zone_county)
    zone["unmatched"] = zone.effective_date.isna()
    zone["fallback"] = ~zone.unmatched & (zone.effective_date != zone.in_effect)

    sections = [
        check_tables(set(counties.fips)),
        check_population_cpi(population, cpi),
        check_damage(damage, events, zone),
        check_big_records(zone, zone_county, population, names),
        check_offices(events, risk),
        check_migration(migration, flows, risk),
        check_derived(risk, matrix),
        check_spots(damage, risk, names),
        check_web(counties, risk, matrix),
    ]
    text = "# Validation report\n\nWritten by `pipeline/08_validate.py`; rerun it instead of editing this file.\n\n"
    path = ROOT / "report" / "validation.md"
    part = path.with_name(path.name + ".part")
    part.write_text(text + "\n\n".join(sections) + "\n", encoding="utf-8")
    part.replace(path)
    log("08_validate", "written", file="report/validation.md", sections=len(sections))


if __name__ == "__main__":
    main()
