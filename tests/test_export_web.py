import importlib

import pandas as pd

export_web = importlib.import_module("07_export_web")


def test_flow_files_keep_the_top_partners_in_order():
    dests = [f"02{n:03d}" for n in range(30)]
    flows = pd.DataFrame({"year_pair": "2018-19", "origin_fips": "01001", "dest_fips": dests,
                          "households": [20 + n for n in range(30)]})
    flows.loc[29, "households"] = 48
    files = export_web.flow_files(flows, ["01001"] + dests, ["2017-18", "2018-19"])
    out = files["01001"]["year_pairs"]["2018-19"]["out"]
    assert len(out) == 25 and out[0] == ["02028", 48] and out[1] == ["02029", 48] and out[-1] == ["02005", 25]
    assert files["01001"]["year_pairs"]["2017-18"] == {"out": [], "in": []}
    assert files["02000"]["year_pairs"]["2018-19"]["in"] == [["01001", 20]]
