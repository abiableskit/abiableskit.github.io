"""Checks for the unemployment page: the stored series are complete and consistent, and the quoted figures match."""
import build_data as b
import phase2  # noqa: F401  (b.phase2 below)

SNAP, S = b.load()
DATA = b.build(SNAP, S)


def test_every_year_present():
    for key in b.CODES:
        assert len(S[key]) == b.LAST - b.FIRST + 1
        assert all(v is not None for v in S[key]), key


def test_rates_are_percentages():
    for key in b.CODES:
        assert all(0 < v < 100 for v in S[key])


def test_total_lies_between_women_and_men():
    # The total rate is a weighted average of the female and male rates.
    for t, f, m in zip(S["total"], S["female"], S["male"]):
        assert min(f, m) - 0.01 <= t <= max(f, m) + 0.01


def test_youth_rate_above_total():
    assert all(yv > t for yv, t in zip(S["youth"], S["total"]))


def test_quoted_figures():
    f = DATA["figures"]
    assert abs(f["total_change_since_2019"] - (S["total"][-1] - S["total"][2019 - b.FIRST])) < 0.06
    assert abs(f["bmths_change"] - 3.4) < 1e-9   # 21.0 - 17.6, as Statistics Botswana reports it


def test_every_official_figure_has_a_source():
    for row in b.OFFICIAL:
        assert row["source"].startswith("https://")
        assert 0 < row["value"] < 100


# ---------- Phase two ----------
P2 = DATA["phase2"]


def test_phase2_snapshot_agrees_with_original_snapshot():
    # Both downloads describe the same ILO series for Botswana.
    snap = b.json.loads((b.HERE / "data" / "phase2_snapshot.json").read_text())
    for key, code in (("total", "SL.UEM.TOTL.ZS"), ("youth", "SL.UEM.1524.ZS")):
        for a, c in zip(S[key], snap["peers"][code]["BWA"]):
            assert abs(a - c) < 0.06, (key, a, c)


def test_decomposition_adds_up():
    for g in ("total", "youth"):
        d = P2["decomposition"][g]
        assert abs(d["from_jobs"] + d["from_participation"] - (d["last"] - d["base"])) < 0.15, g


def test_decomposition_matches_published_rates():
    d = P2["decomposition"]["total"]
    assert abs(d["base"] - S["total"][2019 - b.FIRST]) < 0.25
    assert abs(d["last"] - S["total"][-1]) < 0.25


def test_botswana_youth_rise_is_the_largest_among_peers():
    rows = P2["peers"]["rows"]
    bw = next(r for r in rows if r["iso"] == "BWA")
    assert bw["youth_change"] == max(r["youth_change"] for r in rows)


def test_okun_interval_contains_slope():
    o = P2["okun"]
    for k in ("botswana", "panel"):
        lo, hi = o[k]["ci"]
        assert lo <= o[k]["slope"] <= hi
    assert o["botswana"]["n"] == b.LAST - b.FIRST


def test_sector_shares_are_whole():
    st = P2["structure"]
    assert abs(sum(s["jobs"] for s in st["sectors"]) - 100) < 0.5        # jobs shares cover all employment
    assert sum(s["gdp"] for s in st["sectors"]) < 100                    # GDP shares exclude taxes on products


def test_manufacturing_lowest_among_peers():
    st = P2["structure"]
    assert st["manufacturing_gdp"] == min(v for k, v in st["manufacturing_peers"].items() if k not in ("name", "year"))


def test_official_counts_add_up():
    for y, c in b.phase2.BMTHS.items():
        assert abs(c["employed"] + c["unemployed"] - c["labour_force"]) <= 2, y
        assert abs(c["labour_force"] + c["outside"] - c["pop15"]) <= 2, y
        assert abs(100 * c["unemployed"] / c["labour_force"] - c["rate"]) < 0.06, y


def test_official_survey_agrees_with_ilo_split():
    o = P2["official_check"]
    # In both sources the share of adults with a job rose and participation rose; the rise is from participation.
    assert o["total"]["employment_ratio"][1] > o["total"]["employment_ratio"][0]
    assert o["total"]["from_participation"] > 0 >= o["total"]["from_jobs"]
    assert P2["decomposition"]["total"]["from_participation"] > 0 >= P2["decomposition"]["total"]["from_jobs"]
