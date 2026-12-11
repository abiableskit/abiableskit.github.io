"""Checks for the corridor page: the trade identities hold and the shares make sense."""
import build_data as b

DATA = b.build()


def test_cif_equals_fob_plus_freight_plus_insurance_every_month():
    assert DATA["freight"]["max_cif_gap"] < 0.2   # pula millions; rounding in the published tables only


def test_south_africa_never_more_than_world():
    for rows in DATA["comtrade"].values():
        for r in rows:
            assert 0 < r["south_africa_usd"] < r["world_usd"]
            assert 0 < r["share_pct"] < 100


def test_south_africa_supplies_most_imports():
    assert all(r["share_pct"] > 50 for r in DATA["comtrade"]["imports"])


def test_freight_share_is_plausible():
    for r in DATA["freight"]["years"]:
        assert 2 < r["freight_share_pct"] < 8


def test_years_are_complete_except_the_current_one():
    years = DATA["freight"]["years"]
    assert all(r["months"] == 12 for r in years[:-1])


def test_comtrade_and_statistics_botswana_roughly_agree():
    """Comtrade's 2024 imports in dollars, at an assumed P13 to P15 per dollar, should land near Statistics Botswana's
    CIF total in pula. A loose bound: the two sources revise and value goods differently."""
    usd = next(r["world_usd"] for r in DATA["comtrade"]["imports"] if r["year"] == 2024)
    pula_m = next(r["imports_cif"] for r in DATA["freight"]["years"] if r["year"] == 2024)
    assert 13 * usd / 1e6 * 0.85 < pula_m < 15 * usd / 1e6 * 1.15


def test_corridor_tonnes_add_up():
    c = DATA["corridor"]
    assert abs(sum(h["tonnes"] for h in c["headings"]) - c["tonnes_measured"]) < 1
    assert abs(sum(k["tonnes"] for k in c["categories"]) - c["tonnes_measured"]) < 1


def test_south_africa_records_match_botswanas_imports():
    c = DATA["corridor"]
    # South Africa's export records and Botswana's import records for the same trade should roughly agree.
    assert 85 < c["value_coverage_pct"] < 115
    assert c["corridor_freight_pula_m"] < c["freight_bill_pula_m"]


def test_every_heading_has_a_name_and_plausible_price():
    for h in DATA["corridor"]["headings"]:
        assert h["name"] != h["hs4"], h["hs4"]
        assert h["tonnes"] > 0
        if h["tonnes"] >= 1000:   # small lines of phones or jewellery can be dearer; bulk goods cannot
            assert 10 < h["usd_per_tonne"] < 100_000, h   # US$ a tonne: cement is cheap, chocolate is dear


def test_border_counts_add_up():
    c = DATA["corridor"]
    assert c["north_hgv_per_day"] == sum(p["north"]["hgv_per_day"] for p in c["borders"]["posts"])
    assert c["north_hgv_per_day"] > c["south_hgv_per_day"]   # loaded trucks go north, many return empty


def test_weights_cover_most_value():
    c = DATA["corridor"]
    assert c["value_with_weight_pct"] > 90
    assert all(y["tonnes"] > 0 for y in c["years"])


def test_yearly_tonnes_match_the_detailed_year():
    c = DATA["corridor"]
    y = next(r for r in c["years"] if r["year"] == c["year"])
    assert abs(y["tonnes"] - c["tonnes_measured"]) / c["tonnes_measured"] < 0.01   # 4-digit and 6-digit sums agree
    assert abs(sum(y["categories"].values()) - y["tonnes"]) < 10


def test_freight_per_tonne_is_the_allocation_over_tonnes():
    for y in DATA["corridor"]["years"]:
        assert abs(y["freight_per_tonne_pula"] - y["za_freight_pula_m"] * 1e6 / y["tonnes"]) < 1
        assert 80 < y["mirror_match_pct"] < 115, y


def test_forecast_features_never_see_the_future():
    import numpy as np, forecast
    fr, fob = np.arange(60, dtype=float), np.arange(60, dtype=float)
    t = 40
    for h in forecast.HORIZONS:
        a = forecast._features(fr, fob, t, h)
        fr2, fob2 = fr.copy(), fob.copy()
        fr2[t + 1:] = -999; fob2[t + 1:] = -999
        assert a == forecast._features(fr2, fob2, t, h)


def test_forecast_method_chosen_before_the_test():
    fc = DATA["freight"]["forecast"]
    for h, r in fc["horizons"].items():
        assert r["chosen"] == min(r["methods"], key=lambda k: r["methods"][k]["selection_mae"])
