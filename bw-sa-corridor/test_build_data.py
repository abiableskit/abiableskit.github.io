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
