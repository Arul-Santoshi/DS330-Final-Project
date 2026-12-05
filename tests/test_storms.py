import importlib

import pandas as pd

from common import parse_damage

storms = importlib.import_module("04_storms")


def test_parse_damage():
    values = pd.Series(["2.5K", "10.00M", "1.5B", "0.00K", "150", "K", "2.5k", None, "0T"])
    parsed = parse_damage(values)
    assert list(parsed[:7]) == [2500, 10_000_000, 1_500_000_000, 0, 150, 0, 2500]
    assert parsed[7:].isna().all()


def test_clean_events_maps_hazards_and_dates():
    raw = pd.DataFrame({
        "event_id": ["1", "2"], "year": ["1997", "1997"], "begin_yearmonth": ["199601", "199709"],
        "begin_day": ["9", "21"], "state_fips": ["6", "48"], "event_type": ["Flood", "Rip Current"],
        "cz_type": ["Z", "C"], "cz_fips": ["21", "201"], "damage_property": ["1K", None], "damage_crops": [None, None],
    })
    events = storms.clean_events(raw)
    assert list(events.key) == ["06021", "48201"]
    assert list(events.hazard) == ["flood", "other"]
    assert list(events.year) == [1996, 1997]


def test_match_zones_uses_the_file_in_effect_then_falls_back():
    zone_county = pd.DataFrame({
        "zone": ["A", "B", "A", "C"],
        "effective_date": pd.to_datetime(["2005-01-01", "2005-01-01", "2010-01-01", "2010-01-01"]),
    })
    events = pd.DataFrame({
        "event_id": ["early", "a2007", "a2012", "b2012", "c2007", "lost"],
        "key": ["A", "A", "A", "B", "C", "D"],
        "date": pd.to_datetime(["1999-05-01", "2007-05-01", "2012-05-01", "2012-05-01", "2007-05-01", "2007-05-01"]),
    })
    matched = storms.match_zones(events, zone_county).set_index("event_id")
    used = matched.effective_date.dt.year
    assert used.drop("lost").to_dict() == {"early": 2005, "a2007": 2005, "a2012": 2010, "b2012": 2005, "c2007": 2010}
    assert pd.isna(used["lost"])
    assert matched.in_effect.dt.year.to_dict() == {
        "early": 2005, "a2007": 2005, "a2012": 2010, "b2012": 2010, "c2007": 2005, "lost": 2005}


def test_split_weights_by_population_share():
    pairs = pd.DataFrame({"event_id": ["1", "1", "2", "2", "3", "3"], "year": 1997,
                          "fips": ["01001", "01003", "01001", "02230", "02230", "02275"]})
    population = pd.DataFrame({"fips": ["01001", "01003"], "year": 1997, "population": [100, 300]})
    weights = storms.split_weights(pairs, population).weight
    assert list(weights) == [0.25, 0.75, 1.0, 0.0, 0.5, 0.5]


def test_county_damage_counts_a_split_event_once():
    rows = pd.DataFrame({"event_id": ["1", "1", "2"], "fips": ["01001", "01003", "01001"], "year": 2025,
                         "hazard": "flood", "weight": [0.25, 0.75, 1.0],
                         "damage_property": [1000.0, 1000.0, None], "damage_crops": [None, None, None]})
    cpi = pd.DataFrame({"year": [2025], "factor_to_2025": [1.0]})
    damage = storms.county_damage(rows, cpi).set_index("fips")
    assert damage.events.to_dict() == {"01001": 1.25, "01003": 0.75}
    assert damage.blank_damage_events.to_dict() == {"01001": 1.0, "01003": 0.0}
    assert damage.damage_nominal.to_dict() == {"01001": 250.0, "01003": 750.0}
