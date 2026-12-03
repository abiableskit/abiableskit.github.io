"""Tests for the food imports analysis: run with `pytest` in this folder."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import analysis as a

HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def panel():
    return a.load_panel()


def test_data_is_complete_and_adds_up():
    d = pd.read_csv(HERE / "data" / "monthly_imports_2023_2026.csv", dtype={"chapter": str})
    wide = d.pivot(index="month", columns="chapter", values="imports_million_pula")
    assert list(wide.index) == list(pd.period_range("2023-01", "2026-08", freq="M").strftime("%Y-%m"))
    assert wide.notna().all().all()
    parts = wide.drop(columns="Total").sum(axis=1)
    assert (parts - wide["Total"]).abs().max() < 0.06  # "Rest" closes the gap, so only rounding remains
    assert wide.loc["2026-08", "Total"] == pytest.approx(1190.1)  # the published August 2026 total


@pytest.mark.parametrize("horizon", [1, 3])
def test_features_never_use_the_future(panel, horizon):
    """Changing every value after month t must not change any feature computed at t."""
    rows = a.build_rows(panel, horizon)
    t = "2025-06"
    changed = panel.copy()
    changed.loc[changed.index > t] *= 3.0
    after = a.build_rows(changed, horizon)
    cols = a.NUMERIC
    before_t, after_t = rows[rows.month == t][cols].to_numpy(), after[after.month == t][cols].to_numpy()
    np.testing.assert_allclose(before_t, after_t)


@pytest.mark.parametrize("horizon", [1, 3])
def test_labels_compare_the_right_months(panel, horizon):
    rows = a.build_rows(panel, horizon)
    r = rows[(rows.chapter == "10") & (rows.month == "2025-06")].iloc[0]
    target = pd.Period("2025-06", "M") + horizon
    assert r.target_month == str(target)
    assert r.rises == int(panel.loc[str(target), "10"] > panel.loc["2025-06", "10"])


def test_training_only_sees_known_outcomes(panel, monkeypatch):
    """Every model fit inside walk_forward may only use rows whose outcome month is not after the prediction month."""
    seen = []
    real = a.walk_forward

    rows = a.build_rows(panel, 3)

    class Spy:
        def __init__(self, model): self.model = model
        def fit(self, X, y):
            seen.append(X.index)
            self.model.fit(X, y); return self
        def predict_proba(self, X): return self.model.predict_proba(X)

    from sklearn.base import clone as sk_clone
    monkeypatch.setattr(a, "clone", lambda m: Spy(sk_clone(m)))
    real(rows, "2025-09", "2025-10", 3)
    months = sorted(rows[(rows.target_month >= "2025-09") & (rows.target_month <= "2025-10")].month.unique())
    for idx, month in zip(seen[::2], months):  # two models per month
        assert rows.loc[idx, "target_month"].max() <= month


def test_published_page_data_matches_the_analysis():
    d = json.loads((HERE / "data.json").read_text())
    for res, h in ((d["one_month"], "1"), (d["three_month"], "3")):
        for m, s in res["methods"].items():
            flags = [(r["flags"][m], r["rises"]) for t in res["test_months"] for r in d["predictions"][h][t]]
            assert sum(f and y for f, y in flags) == s["tp"]
            assert sum(f and not y for f, y in flags) == s["fp"]
            assert s["low"] <= s["auc"] <= s["high"]
        assert res["chosen"] in res["methods"]
