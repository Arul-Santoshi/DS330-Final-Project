"""
Turn NOAA storm events into damage by county, year and hazard, in nominal and 2025 dollars.

Reads data/raw/noaa/StormEvents_details-*.csv.gz, data/interim/zone_county.csv,
data/interim/fips_crosswalk.csv and data/processed/{counties,county_year_population,cpi_annual}.csv.
Writes data/interim/county_year_damage.csv (too large to commit; stage 06 summarizes it).

    py pipeline\\04_storms.py
"""

from pathlib import Path

import pandas as pd

from common import HAZARD_TYPES, STATE_FIPS, log, parse_damage, write_csv

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"
COLUMNS = ["EVENT_ID", "YEAR", "BEGIN_YEARMONTH", "BEGIN_DAY", "STATE_FIPS", "EVENT_TYPE", "CZ_TYPE", "CZ_FIPS",
           "DAMAGE_PROPERTY", "DAMAGE_CROPS"]
MONEY = ["damage_property", "damage_crops", "damage_nominal", "damage_2025"]


def newest_files(folder):
    files = {}
    for path in sorted(folder.glob("StormEvents_details-*.csv.gz")):
        year = path.name.split("_")[3]
        files[year] = path
    return list(files.values())


def clean_events(raw):
    state = raw.state_fips.str.zfill(2)
    date = pd.to_datetime(raw.begin_yearmonth + raw.begin_day.str.zfill(2), format="%Y%m%d")
    hazard = pd.Series("other", index=raw.index)
    for group, types in HAZARD_TYPES.items():
        hazard[raw.event_type.isin(types)] = group
    # year comes from the begin date: the 1997 file holds 8 events that began in January 1996
    return pd.DataFrame({
        "event_id": raw.event_id,
        "year": date.dt.year,
        "date": date,
        "state_fips": state,
        "cz_type": raw.cz_type,
        "key": state + raw.cz_fips.str.zfill(3),
        "event_type": raw.event_type,
        "hazard": hazard,
        "damage_property": parse_damage(raw.damage_property),
        "damage_crops": parse_damage(raw.damage_crops),
    })


def match_zones(events, zone_county):
    files = zone_county[["zone", "effective_date"]].drop_duplicates().sort_values("effective_date")
    dates = files[["effective_date"]].drop_duplicates()
    events = events.rename(columns={"key": "zone"}).sort_values("date").reset_index(drop=True)
    in_effect = pd.merge_asof(events, dates, left_on="date", right_on="effective_date")
    before = pd.merge_asof(events, files, left_on="date", right_on="effective_date", by="zone")
    after = pd.merge_asof(events, files, left_on="date", right_on="effective_date", by="zone", direction="forward")
    events["in_effect"] = in_effect.effective_date.fillna(dates.effective_date.min())
    events["effective_date"] = before.effective_date.fillna(after.effective_date)
    return events


def split_weights(pairs, population):
    pairs = pairs.merge(population, on=["fips", "year"], how="left", validate="many_to_one")
    total = pairs.groupby("event_id").population.transform("sum")
    counties = pairs.groupby("event_id").fips.transform("size")
    pairs["weight"] = pairs.population.fillna(0) / total
    no_population = total == 0
    pairs.loc[no_population, "weight"] = 1 / counties[no_population]
    return pairs


def county_damage(rows, cpi):
    rows = rows.merge(cpi[["year", "factor_to_2025"]], on="year", validate="many_to_one")
    # events are split like damage, so a zone event adds up to one event across its counties
    rows["blank"] = (rows.damage_property.isna() & rows.damage_crops.isna()) * rows.weight
    rows["damage_property"] = rows.damage_property * rows.weight
    rows["damage_crops"] = rows.damage_crops * rows.weight
    rows["damage_nominal"] = rows.damage_property.fillna(0) + rows.damage_crops.fillna(0)
    rows["damage_2025"] = rows.damage_nominal * rows.factor_to_2025
    damage = rows.groupby(["fips", "year", "hazard"], as_index=False).agg(
        events=("weight", "sum"), damage_property=("damage_property", "sum"),
        damage_crops=("damage_crops", "sum"), damage_nominal=("damage_nominal", "sum"),
        damage_2025=("damage_2025", "sum"), blank_damage_events=("blank", "sum"))
    damage[MONEY] = damage[MONEY].round(2)
    damage[["events", "blank_damage_events"]] = damage[["events", "blank_damage_events"]].round(4)
    return damage


def main():
    ids = set(pd.read_csv(PROCESSED / "counties.csv", dtype=str).fips)
    crosswalk = pd.read_csv(INTERIM / "fips_crosswalk.csv", dtype=str)
    crosswalk = dict(zip(crosswalk.old_fips, crosswalk.fips))
    zone_county = pd.read_csv(INTERIM / "zone_county.csv", dtype={"zone": str, "fips": str},
                              parse_dates=["effective_date"])
    population = pd.read_csv(PROCESSED / "county_year_population.csv", dtype={"fips": str},
                             usecols=["fips", "year", "population"])
    cpi = pd.read_csv(PROCESSED / "cpi_annual.csv")

    frames = []
    for path in newest_files(ROOT / "data" / "raw" / "noaa"):
        raw = pd.read_csv(path, usecols=COLUMNS, dtype=str, encoding="latin-1").rename(columns=str.lower)
        events = clean_events(raw)
        marine = events.cz_type == "M"
        outside = ~marine & ~events.state_fips.isin(STATE_FIPS.values())
        unparseable = ((raw.damage_property.notna() & events.damage_property.isna())
                       | (raw.damage_crops.notna() & events.damage_crops.isna()))
        log("04_storms", "noaa_file", file=path.name, rows=len(raw), dropped_marine=int(marine.sum()),
            dropped_outside_states=int(outside.sum()), unparseable_damage=int(unparseable.sum()),
            began_in_other_year=int((raw.year.astype(int) != events.year).sum()))
        frames.append(events[~marine & ~outside])
    events = pd.concat(frames, ignore_index=True)
    events["damage"] = events.damage_property.fillna(0) + events.damage_crops.fillna(0)
    for event_type, n in events.event_type[events.hazard == "other"].value_counts().items():
        log("04_storms", "type_in_other", event_type=f'"{event_type}"', events=n)

    county = events[events.cz_type == "C"].copy()
    county["fips"] = county.key.replace(crosswalk)
    county["unknown"] = ~county.fips.isin(ids)
    zone = match_zones(events[events.cz_type == "Z"], zone_county)
    zone["unmatched"] = zone.effective_date.isna()
    zone["fallback"] = ~zone.unmatched & (zone.effective_date != zone.in_effect)
    for year, e in events.groupby("year"):
        c, z = county[county.year == year], zone[zone.year == year]
        log("04_storms", "matched", year=year, events=len(e), county_events=len(c),
            dropped_unknown_county=int(c.unknown.sum()), zone_events=len(z), zone_fallback=int(z.fallback.sum()),
            dropped_zone_unmatched=int(z.unmatched.sum()),
            unmatched_damage_pct=round(100 * z.damage[z.unmatched].sum() / e.damage.sum(), 2),
            blank_damage_pct=round(100 * (e.damage_property.isna() & e.damage_crops.isna()).mean(), 2))

    pairs = zone[~zone.unmatched].merge(zone_county[["zone", "effective_date", "fips"]], on=["zone", "effective_date"])
    zone_rows = split_weights(pairs[["event_id", "year", "fips"]], population)
    no_population = zone_rows.population.isna().groupby(zone_rows.event_id)
    log("04_storms", "zone_split", events=zone_rows.event_id.nunique(), pairs=len(zone_rows),
        events_with_unpopulated_county=int(no_population.any().sum()),
        equal_split_events=int(no_population.all().sum()))

    rows = pd.concat([county[~county.unknown][["event_id", "fips"]].assign(weight=1.0),
                      zone_rows[["event_id", "fips", "weight"]]])
    rows = rows.merge(events[["event_id", "year", "hazard", "damage_property", "damage_crops"]], on="event_id",
                      validate="many_to_one")
    damage = county_damage(rows, cpi).sort_values(["fips", "year", "hazard"])
    kept = county.damage[~county.unknown].sum() + zone.damage[~zone.unmatched].sum()
    weights = zone_rows.groupby("event_id").weight.sum()
    kept_events = (~county.unknown).sum() + zone_rows.event_id.nunique()

    assert events.event_id.is_unique and ((weights - 1).abs() < 1e-9).all()
    assert not damage.duplicated(["fips", "year", "hazard"]).any() and set(damage.fips) <= ids
    assert set(damage.hazard) <= set(HAZARD_TYPES) | {"other"} and damage.year.between(1996, 2025).all()
    assert (damage[MONEY] >= 0).all().all() and abs(damage.damage_nominal.sum() - kept) < 1e-6 * kept
    assert abs(damage.events.sum() - kept_events) < 1

    write_csv(damage, INTERIM / "county_year_damage.csv")
    log("04_storms", "written", rows=len(damage), counties=damage.fips.nunique(), events=round(damage.events.sum()),
        damage_nominal_bn=round(damage.damage_nominal.sum() / 1e9, 2),
        damage_2025_bn=round(damage.damage_2025.sum() / 1e9, 2))


if __name__ == "__main__":
    main()
