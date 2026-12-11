"""Checks for the unemployment page: the stored series are complete and consistent, and the quoted figures match."""
import build_data as b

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
