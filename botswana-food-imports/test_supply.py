"""Tests for the cereals production-vs-imports data: run with `pytest` in this folder."""

import json
from pathlib import Path

import pandas as pd
import pytest

import build_supply as b

HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def built():
    return b.build()


def test_checks_pass_and_cover_every_crop_and_year(built):
    table, _ = built
    assert len(table) == len(b.CROPS) * len(b.YEARS)
    assert set(table.crop) == set(b.CROPS) and set(table.year) == set(b.YEARS)


def test_local_share_formula(built):
    table, _ = built
    t = table.dropna(subset=["production_tonnes"])
    expected = 100 * t.production_tonnes / (t.production_tonnes + t.import_tonnes)
    assert (expected.round(1) - t.local_share_pct).abs().max() < 0.06


def test_unofficial_production_is_flagged(built):
    table, _ = built
    est = table[(table.year == 2024) & table.crop.isin(["Maize", "Sorghum"])]
    assert not est.production_official.any()  # round outside estimates must never be shown as official
    assert table[table.crop == "Rice"].production_tonnes.isna().all()  # no record is not zero


def test_check_fails_when_sources_disagree(monkeypatch):
    real = b.comtrade

    def inflated():
        ct = real().copy()
        ct.loc[(2024, "10"), "usd"] *= 2  # would imply about 6.8 pula per dollar
        return ct

    monkeypatch.setattr(b, "comtrade", inflated)
    with pytest.raises(AssertionError, match="disagree"):
        b.build()


def test_published_page_data_matches_the_csv():
    page = pd.DataFrame(json.loads((HERE / "supply.json").read_text())["rows"])
    csv = pd.read_csv(HERE / "data" / "cereals_supply_2021_2024.csv", dtype={"hs_code": str})
    pd.testing.assert_frame_equal(page[csv.columns].reset_index(drop=True), csv, check_dtype=False)
