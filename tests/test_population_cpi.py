import importlib

import pandas as pd

population_cpi = importlib.import_module("03_population_cpi")


def test_read_1990s_sums_the_eight_columns(tmp_path):
    text = "\r\n".join([
        "(CO-99-10)  Population Estimates for Counties",
        "Year  FIPS                     Alaska  Pacific",
        "1995 01001    30445     8122       72      159      295       54        0        7 ",
        "1996 01001    31226     8392       72      170      328       54        0        9 ",
    ])
    (tmp_path / "co-99-10.txt").write_bytes(text.encode("latin-1"))
    pop = population_cpi.read_1990s(tmp_path / "co-99-10.txt", range(1996, 2000))
    assert pop.to_dict("records") == [
        {"fips": "01001", "year": 1996, "population": 40251, "source_vintage": "co-99-10"}]


def test_harmonize_sums_merged_counties():
    pop = pd.DataFrame({"fips": ["51560", "51005", "46113"], "year": 1999,
                        "population": [4000, 12000, 13000], "source_vintage": "co-99-10"})
    out = population_cpi.harmonize(pop, {"51560": "51005", "46113": "46102"})
    assert dict(zip(out.fips, out.population)) == {"46102": 13000, "51005": 16000}


def test_connecticut_grows_2020_counties_at_the_state_rate():
    base = pd.DataFrame({"fips": ["09001", "09003"], "year": 2020, "population": [1000, 3000]})
    totals = pd.DataFrame({"year": [2020, 2021], "population": [5000, 5500]})
    out = population_cpi.connecticut(base, totals)
    assert list(out.population) == [1000, 3000, 1100, 3300]
    assert set(out.source_vintage) == {"ct_2020_scaled"}


def test_cpi_annual_averages_available_months(tmp_path):
    months = pd.date_range("2024-01-01", "2025-12-01", freq="MS")
    values = [100.0] * 12 + [110.0] * 9 + [None] + [110.0] * 2
    pd.DataFrame({"observation_date": months, "CPIAUCNS": values}).to_csv(tmp_path / "cpi.csv", index=False)
    cpi = population_cpi.cpi_annual(tmp_path / "cpi.csv")
    assert cpi.to_dict("records") == [
        {"year": 2024, "cpi_u": 100.0, "months": 12, "factor_to_2025": 1.1},
        {"year": 2025, "cpi_u": 110.0, "months": 11, "factor_to_2025": 1.0},
    ]
