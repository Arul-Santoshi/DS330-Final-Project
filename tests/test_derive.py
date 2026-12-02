import importlib

import pandas as pd

derive = importlib.import_module("06_derive")


def test_years_without_damage_count_as_zero():
    population = pd.DataFrame({"fips": ["01001", "01001"], "year": [2016, 2017], "population": [1000, 1000]})
    damage = pd.DataFrame({"fips": ["01001", "01001"], "year": [2016, 2016], "hazard": ["flood", "winter"],
                           "damage_2025": [30000.0, 10000.0]})
    rows = derive.damage_per_person(damage, population)
    assert list(rows.damage_pc) == [40.0, 0.0]
    assert derive.window_mean(rows, 2016, 2025)["01001"] == 20.0


def test_level_matrix_shares_add_up_per_origin_level():
    flows = pd.DataFrame({"year_pair": "2017-18", "origin_level": [1, 1, 1, 5], "dest_level": [1, 5, 5, 1],
                          "households": [30, 50, 20, 40]})
    matrix = derive.level_matrix(flows)
    assert matrix.to_dict("records") == [
        {"year_pair": "2017-18", "origin_level": 1, "dest_level": 1, "households": 30, "share_of_origin": 0.3},
        {"year_pair": "2017-18", "origin_level": 1, "dest_level": 5, "households": 70, "share_of_origin": 0.7},
        {"year_pair": "2017-18", "origin_level": 5, "dest_level": 1, "households": 40, "share_of_origin": 1.0},
    ]
