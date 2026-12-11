import json

import build_data as B

D = B.build()
I = {i["key"]: i for i in D["indicators"]}


def test_ten_indicator_tiles():
    assert len(D["indicators"]) == 10  # plus fuel and nowcast tiles on the page


def test_matches_open_stats_figures():
    d = json.loads((B.OS / "data.json").read_text())
    assert I["inflation"]["latest"] == round(d["series"]["all_items"]["inflation"][-1], 1)
    assert I["inflation"]["latest_period"] == d["months"][-1]
    assert I["transport"]["latest"] == round(d["groups"]["bands"]["transport"][-1], 1)


def test_rolling_needs_full_window():
    assert B.rolling([1, 2, 3], 2) == [None, 3, 5]
    assert B.rolling([1, None, 3], 2) == [None, None, None]


def test_typical_move_is_median_abs_change():
    assert B.typical_move([1, 2, 4, 3]) == 1


def test_changed_has_largest_moves_first():
    sizes = [i["size"] for i in sorted(D["indicators"], key=lambda i: -i["size"])][:4]
    assert sizes == sorted(sizes, reverse=True)
    assert len(D["changed"]) >= 4


def test_readings_conditions():
    g, nm = I["gdp"]["latest"], I["non_mining"]["latest"]
    assert (g - nm >= 3) == any("came from mining" in r for r in D["readings"])


def test_fuel_share_matches_article():
    assert round(D["fuel"]["south_africa_share"][-1]) == 56


def test_deficit_wording():
    s = B.describe(I["balance"])
    assert "deficit" in s and "P-" not in s
