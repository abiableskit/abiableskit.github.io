import analysis as A

D = A.load_fuel()
T = A.origin_table(D)


def test_bad_2021_weights_excluded():
    assert "2021" not in T


def test_shares_use_reported_total_when_present():
    assert T["2024"]["710"]["share_pct"] == 56.49
    assert T["2023"]["710"]["share_pct"] == 72.54
    assert T["2019"]["710"]["share_pct"] == 85.21


def test_tiny_partners_dropped():
    assert "716" not in T["2023"] and "716" in T["2024"]


def test_south_africa_fall_2024():
    drop = T["2023"]["710"]["tonnes"] - T["2024"]["710"]["tonnes"]
    assert 199_000 < drop < 200_000


def test_replacement_by_namibia_and_mozambique():
    gain = sum(T["2024"][p]["tonnes"] - T["2023"][p]["tonnes"] for p in ("516", "508"))
    assert 145_000 < gain < 146_000


def test_unit_values():
    assert T["2024"]["516"]["usd_per_t"] == 860 and T["2024"]["710"]["usd_per_t"] == 967


def test_namibia_price_gap_not_stable():
    per_year, pooled = A.namibia_vs_sa(T)
    assert per_year["2024"] < -10 and per_year["2020"] > 100
    assert pooled > 0


def test_freight_years_and_placebo():
    rows = A.monthly_freight()
    ys = {y["year"]: y["share_pct"] for y in A.year_shares(rows)}
    assert ys["2023/24"] < ys["2024/25"] < ys["2025/26"]
    p = A.placebo(rows)
    assert p["2022-04"] >= p["2024-04"] - 0.1  # the rise started before the mandate


def test_freight_share_matches_corridor_page_2025():
    rows = A.monthly_freight()
    s = [r for r in rows if r["month"].startswith("2025")]
    assert len(s) == 12
    assert round(100 * sum(r["freight"] for r in s) / sum(r["fob"] for r in s), 2) == 4.82


def test_break_tests_2022_clearer_than_2024():
    b = {(x["date"], x["seasonal"]): x for x in A.build()["breaks"]}
    for seasonal in (False, True):
        assert b[("2022-04", seasonal)]["p"] < 0.05
        assert b[("2024-04", seasonal)]["p"] > 0.05


def test_map_data_matches_the_origin_table():
    """The fuel map embeds its numbers in the page; they must be the same tonnes and shares as the analysis."""
    import json, pathlib, re
    page = pathlib.Path(__file__).with_name("index.html").read_text()
    embedded = json.loads(re.search(r'<script type="application/json" id="fm-data">(.*?)</script>', page).group(1))
    table = A.origin_table(A.load_fuel())
    for year, row in table.items():
        for code, v in row.items():
            if code == "total_tonnes":
                continue
            assert embedded[year][code] == {"t": v["tonnes"], "s": v["share_pct"]}
