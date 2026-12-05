"""Checks for forecast.py on synthetic CPI series (no downloads needed)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import forecast


def write_series(path, n=150, growth=0.004, shock_at=None, two_bases=False):
    months = pd.period_range("2010-01", periods=n, freq="M").strftime("%Y-%m")
    level = 100 * (1 + growth) ** np.arange(n)
    if shock_at is not None:
        level[shock_at:] *= 1.06
    rows = []
    for i, m in enumerate(months):
        infl = round(100 * (level[i] / level[i - 12] - 1), 1) if i >= 12 else 4.9
        for me in ["all_items", *forecast.COMPONENTS, "all_tradeables"]:
            if two_bases and i < 80:  # old base: a different scale, overlapping the new one for 20 months
                rows.append({"release": "x", "base": "2006-09", "month": m, "measure": me, "index": round(level[i] * 1.8, 1), "inflation": infl})
            if not two_bases or i >= 60:
                rows.append({"release": "x", "base": "2018-12", "month": m, "measure": me, "index": round(level[i], 1), "inflation": infl})
    pd.DataFrame(rows).to_csv(path, index=False)
    return level


def test_base_effects_are_exact_when_the_future_is_known(tmp_path):
    level = write_series(tmp_path / "s.csv")
    df = forecast.load(tmp_path / "s.csv")
    t, h = 100, 6
    true_m = np.log(df["level"]).diff().iloc[t + 1: t + h + 1].to_numpy()
    assert forecast.base_effect_forecast(df, t, h, true_m) == pytest.approx(100 * (df["level"].iat[t + h] / df["level"].iat[t + h - 12] - 1))


def test_a_past_jump_drops_out_of_the_annual_rate(tmp_path):
    """A one-off 6% price jump lifts annual inflation for 12 months; base effects foresee when it falls out."""
    write_series(tmp_path / "s.csv", n=150, shock_at=130)
    df = forecast.load(tmp_path / "s.csv")
    t = 135  # 5 months after the jump; it falls out of the comparison 7 months later
    steady = np.repeat(np.log(1.004), 9)
    before = forecast.base_effect_forecast(df, t, 6, steady[:6])
    after = forecast.base_effect_forecast(df, t, 9, steady)
    assert before > 9 and after < 6


def test_models_never_see_the_future(tmp_path, monkeypatch):
    write_series(tmp_path / "s.csv", n=110)
    df = forecast.load(tmp_path / "s.csv")
    seen = []
    real = forecast.features

    def spy(df_, s, h):
        seen.append((s, h))
        return real(df_, s, h)

    monkeypatch.setattr(forecast, "features", spy)
    h = 3
    forecast.forecasts(df, h)
    # Calls come as: training rows 13, 14, ... then the forecast row t, once per model. Split them into those
    # groups and check that every training row's outcome (s + h) was already published at t.
    groups, cur = [], []
    for s, _ in seen:
        if cur and s < cur[-1]:
            groups.append(cur); cur = []
        cur.append(s)
    groups.append(cur)
    assert len(groups) > 10
    for g in groups:
        *train, t = g
        assert train and max(train) + h <= t


def test_old_base_is_chained_onto_the_new_one(tmp_path):
    level = write_series(tmp_path / "s.csv", two_bases=True)
    df = forecast.load(tmp_path / "s.csv")
    # Monthly changes come out the same on both sides of the base change (no jump at the link).
    assert df["m"].iloc[1:].std() < 0.001
    assert df["level"].iat[10] == pytest.approx(level[10], rel=0.002)


def test_missing_months_stop_the_run(tmp_path):
    write_series(tmp_path / "s.csv")
    d = pd.read_csv(tmp_path / "s.csv")
    d[d["month"] != "2014-05"].to_csv(tmp_path / "gap.csv", index=False)
    with pytest.raises(ValueError, match="2014-05"):
        forecast.load(tmp_path / "gap.csv")


def test_bootstrap_interval_contains_a_clear_gain():
    rng = np.random.default_rng(1)
    base = rng.normal(0, 2, 60)
    model = base * 0.5
    lo, hi = forecast.block_bootstrap_gain(base, model)
    assert 0 < lo < hi



def test_backtest_output_keeps_no_change_when_it_is_chosen(tmp_path, monkeypatch):
    """The page plots actual, "no change" and the chosen method at every horizon, including one where
    "no change" itself wins the selection."""
    write_series(tmp_path / "s.csv", n=110)
    df = forecast.load(tmp_path / "s.csv")
    monkeypatch.setattr(forecast, "HORIZONS", (3,))
    monkeypatch.setattr(forecast, "SELECTION", ("2015-01", "2016-12"))
    monkeypatch.setattr(forecast, "TEST_FROM", "2017-01")
    real = forecast.mae
    monkeypatch.setattr(forecast, "mae", lambda f, m, *a: 0.0 if m == "No change" else real(f, m, *a))
    r = forecast.evaluate(df)[3]
    assert r["chosen"] == "No change"
    assert set(r["test"]) == {"target", "actual", "No change", "chosen"}
    assert len({len(v) for v in r["test"].values()}) == 1


def test_real_time_choice_only_uses_published_outcomes():
    """A method that is perfect only in the future must not be picked before its record exists."""
    months = pd.period_range("2015-01", periods=60, freq="M")
    actual = np.zeros(60)
    good_late = np.where(np.arange(60) >= 40, 0.0, 5.0)   # right only from row 40 on
    f = pd.DataFrame({"origin": (months - 1).strftime("%Y-%m"), "target": months.strftime("%Y-%m"), "actual": actual,
                      "No change": np.full(60, 1.0), "Late": good_late})
    pick = forecast.realtime_choice(f, ["No change", "Late"], window=12)
    assert (pick.iloc[6:41].dropna() == 1.0).all()      # "Late" has no good record yet
    assert (pick.iloc[55:] == 0.0).all()                 # once its record is published, it's chosen


def test_fuel_method_ignores_oil_prices_after_the_origin(tmp_path):
    write_series(tmp_path / "s.csv", n=150)
    df = forecast.load(tmp_path / "s.csv")
    df["oil_zar"] = np.log(np.linspace(500, 900, len(df))) + 0.05 * np.sin(np.arange(len(df)))
    t, h = 120, 6
    before = forecast.base_effect_forecast(df, t, h, forecast.fuel_m(df, t, h))
    df.loc[df.index[t + 1:], "oil_zar"] += 1.0      # change every oil price after the origin
    after = forecast.base_effect_forecast(df, t, h, forecast.fuel_m(df, t, h))
    assert before == pytest.approx(after)
