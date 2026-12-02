"""Shared pieces for the pipeline scripts."""

import pandas as pd

STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10",
    "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19",
    "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35",
    "NY": "36", "NC": "37", "ND": "38", "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44",
    "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56",
}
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


def write_csv(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    df.to_csv(part, index=False)
    part.replace(path)


def parse_damage(values):
    parts = values.str.upper().str.extract(r"^\s*(\d*\.?\d*)\s*([HKMB]?)\s*$")
    number = pd.to_numeric(parts[0], errors="coerce").mask(parts[0].isin(["", "."]), 0)
    return number * parts[1].map(DAMAGE_UNITS)
