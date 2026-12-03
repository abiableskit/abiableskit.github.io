"""Cereals: how much Botswana grows versus how much it imports, 2021-2024 (annual).

Sources
  * Production: FAOSTAT, Crops and livestock products (data/sources/faostat_botswana_production_2010_2024.csv,
    every value kept with its FAOSTAT flag, so official figures can be told apart from estimates).
  * Imports: UN Comtrade, Botswana as reporter, imports from the world (data/comtrade/*.json, the saved answers to
    the public API queries in COMTRADE_QUERY, so the build runs offline and anyone can re-run the queries).

Checks I added (the script stops if one fails):
  * FAOSTAT is internally consistent: production = harvested area x yield (within 1%);
  * the four grains are part of, and not more than, Comtrade's total for HS chapter 10;
  * Comtrade agrees with Statistics Botswana: chapter 10 imports in pula (from data/monthly_imports_2023_2026.csv)
    divided by Comtrade's US dollars must give an exchange rate between 12 and 15 pula per dollar in 2023 and 2024.

I kept this annual data separate on purpose: it is described on its own and is not fed into the monthly prediction model: four yearly
values cannot be lined up with 44 monthly ones without inventing the months in between.

    python build_supply.py      # writes data/cereals_supply_2021_2024.csv and supply.json
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
YEARS = [2021, 2022, 2023, 2024]
COMTRADE_QUERY = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=72&period={year}"
                  "&flowCode=M&cmdCode={codes}&partnerCode=0")
# FAOSTAT item -> Comtrade HS heading for the grain
CROPS = {"Maize": ("Maize (corn)", "1005"), "Sorghum": ("Sorghum", "1007"), "Wheat": ("Wheat", "1001"), "Rice": ("Rice", "1006")}
FLOURS = {"1101": "Wheat flour", "1102": "Other cereal flours", "1103": "Cereal groats and meal", "1104": "Worked grains"}
# I keep FAOSTAT's flag on every value so official figures can be told apart from estimates.
OFFICIAL = {"A"}  # FAOSTAT flag A = official figure


def comtrade() -> pd.DataFrame:
    rows = []
    for prefix in ("ct", "fl"):
        for y in YEARS:
            for r in json.loads((DATA / "comtrade" / f"{prefix}_{y}.json").read_text())["data"]:
                rows.append({"year": int(r["period"]), "hs": r["cmdCode"], "usd": r["primaryValue"],
                             "tonnes": (r["netWgt"] or 0) / 1000})
    return pd.DataFrame(rows).set_index(["year", "hs"])


def faostat() -> pd.DataFrame:
    f = pd.read_csv(DATA / "sources" / "faostat_botswana_production_2010_2024.csv")
    return f[f["item"].isin([v[0] for v in CROPS.values()]) & f["year"].isin(YEARS)]


def build() -> tuple[pd.DataFrame, dict]:
    ct, fao = comtrade(), faostat()

    # check 1: production = area x yield (yield in kg/ha)
    wide = fao.pivot_table(index=["item", "year"], columns="element", values="value")
    grown = wide.dropna(subset=["Area harvested", "Yield"])
    # If area x yield doesn't give the production figure, something is wrong with how I read the data.
    gap = (grown["Area harvested"] * grown["Yield"] / 1000 / grown["Production"] - 1).abs()
    assert gap.max() < 0.01, f"FAOSTAT production != area x yield for {gap.idxmax()} ({gap.max():.1%})"

    # check 2: the grains are part of chapter 10
    for y in YEARS:
        parts = sum(ct.loc[(y, hs), "usd"] for _, hs in CROPS.values())
        assert parts <= ct.loc[(y, "10"), "usd"], f"{y}: grains exceed the chapter 10 total"

    # check 3: Comtrade agrees with Statistics Botswana (implied pula per dollar)
    sb = pd.read_csv(DATA / "monthly_imports_2023_2026.csv", dtype={"chapter": str})
    sb = sb[sb.chapter == "10"].assign(year=lambda d: d.month.str[:4].astype(int)).groupby("year").imports_million_pula.sum()
    # Pula divided by dollars should give the real exchange rate (about 13.6) if both sources describe the same trade.
    implied = {y: round(sb[y] * 1e6 / ct.loc[(y, "10"), "usd"], 2) for y in (2023, 2024)}
    for y, rate in implied.items():
        assert 12 < rate < 15, f"{y}: Comtrade and Statistics Botswana disagree (implied {rate} pula per dollar)"

    prod = fao[fao.element == "Production"].set_index(["item", "year"])
    rows = []
    for crop, (item, hs) in CROPS.items():
        for y in YEARS:
            p = prod.loc[(item, y)] if (item, y) in prod.index else None
            imp = ct.loc[(y, hs)]
            produced = None if p is None else float(p["value"])
            rows.append({
                "year": y, "crop": crop, "hs_code": hs,
                "production_tonnes": produced,
                "production_flag": "No FAOSTAT record" if p is None else p["flag_description"],
                "production_official": bool(p is not None and p["flag"] in OFFICIAL),
                "import_tonnes": round(imp["tonnes"], 1), "import_usd": round(imp["usd"]),
                "import_usd_per_tonne": round(imp["usd"] / imp["tonnes"], 2),
                # Local share = what Botswana grew / (what it grew + what it imported). It ignores exports and stock changes.
                "local_share_pct": None if produced is None else round(100 * produced / (produced + imp["tonnes"]), 1),
            })
    table = pd.DataFrame(rows)

    flour = {y: round(sum(ct.loc[(y, hs), "tonnes"] for hs in FLOURS)) for y in YEARS}
    grain = {y: round(sum(ct.loc[(y, hs), "tonnes"] for _, hs in CROPS.values())) for y in YEARS}
    summary = {
        "source": "FAOSTAT (production) and UN Comtrade (imports), 2021-2024",
        "years": YEARS, "crops": list(CROPS),
        "rows": json.loads(table.to_json(orient="records")),
        "checks": {"implied_pula_per_usd": implied, "flour_tonnes": flour, "grain_tonnes": grain},
    }
    return table, summary


def main() -> None:
    table, summary = build()
    table.to_csv(DATA / "cereals_supply_2021_2024.csv", index=False)
    (HERE / "supply.json").write_text(json.dumps(summary, separators=(",", ":")))
    print(table.to_string(index=False))
    print("checks:", summary["checks"])


if __name__ == "__main__":
    main()
