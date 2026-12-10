"""Botswana–South Africa trade corridor: how much of Botswana's trade runs through South Africa, and what it costs to move.

Two real, public sources:

  * UN Comtrade (public preview API): Botswana's annual imports from the world and from South Africa, 2020-2024,
    and exports for 2020-2022 (later export years could not be retrieved through the preview API). US dollars.
  * Botswana Open Stats: Statistics Botswana's monthly trade digests, parsed by my own pipeline, which split every
    month's imports into the value of the goods (FOB), the freight and the insurance paid to bring them in. Pula.

Statistics Botswana's digests don't split freight by partner country, so the freight figures are for all imports.

Run:  python build_data.py     (standard library only; reads ../botswana-open-stats/trade_monthly.csv)
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
TRADE_CSV = HERE.parent / "botswana-open-stats" / "trade_monthly.csv"

COMTRADE_URL = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=72&period={year}&flowCode={flow}"
                "&cmdCode=TOTAL&partnerCode=0,710")
# primaryValue in US dollars, retrieved 10-11 December 2026. partner 0 = world, 710 = South Africa.
COMTRADE = {
    "M": {2020: (6605141603.255, 3850320815.019), 2021: (8462769246.193, 4638793131.182),
          2022: (8114914546.663, 5084872335.25), 2023: (6417467724.96, 4173143143.402),
          2024: (7114053253.409, 4258680890.266)},
    "X": {2020: (4376456237.842, 581776644.954), 2021: (7474891657.999, 681855998.661),
          2022: (8414813595.923, 848793617.111)},
}


def comtrade() -> dict:
    out = {}
    for flow, years in COMTRADE.items():
        rows = []
        for y, (world, za) in sorted(years.items()):
            rows.append({"year": y, "world_usd": world, "south_africa_usd": za, "share_pct": round(100 * za / world, 1),
                         "url": COMTRADE_URL.format(year=y, flow=flow)})
        out["imports" if flow == "M" else "exports"] = rows
    return out


def freight() -> dict:
    """Latest published value for every month and measure, then yearly totals (pula millions)."""
    latest = {}
    with open(TRADE_CSV) as f:
        for r in csv.DictReader(f):
            k = (r["month"], r["measure"])
            if k not in latest or r["release"] > latest[k][0]:
                latest[k] = (r["release"], float(r["value"]))
    months = sorted({m for m, _ in latest})
    year = defaultdict(lambda: defaultdict(float))
    count = defaultdict(int)
    for m in months:
        for meas in ("imports_cif", "imports_fob", "freight", "insurance"):
            year[m[:4]][meas] += latest[(m, meas)][1]
        count[m[:4]] += 1
    rows = []
    for y in sorted(year):
        d = year[y]
        rows.append({"year": int(y), "months": count[y], "imports_cif": round(d["imports_cif"], 1),
                     "imports_fob": round(d["imports_fob"], 1), "freight": round(d["freight"], 1),
                     "insurance": round(d["insurance"], 1),
                     "freight_share_pct": round(100 * d["freight"] / d["imports_cif"], 2)})
    monthly_check = max(abs(latest[(m, "imports_cif")][1] - latest[(m, "imports_fob")][1] - latest[(m, "freight")][1]
                            - latest[(m, "insurance")][1]) for m in months)
    return {"years": rows, "first_month": months[0], "last_month": months[-1], "max_cif_gap": round(monthly_check, 3)}


def build() -> dict:
    ct, fr = comtrade(), freight()
    full = [r for r in fr["years"] if r["months"] == 12]
    imp = ct["imports"]
    last = full[-1]
    avg_2019_2021 = sum(r["freight_share_pct"] for r in full if 2019 <= r["year"] <= 2021) / 3
    return {
        "comtrade": ct, "freight": fr,
        "figures": {
            "za_import_share_min": min(r["share_pct"] for r in imp), "za_import_share_max": max(r["share_pct"] for r in imp),
            "za_import_share_latest": imp[-1]["share_pct"], "za_import_latest_year": imp[-1]["year"],
            "za_imports_latest_usd": imp[-1]["south_africa_usd"],
            "za_export_share_latest": ct["exports"][-1]["share_pct"], "za_export_latest_year": ct["exports"][-1]["year"],
            "freight_latest_year": last["year"], "freight_latest_bn": round(last["freight"] / 1000, 2),
            "freight_share_latest": last["freight_share_pct"], "freight_share_2019_2021": round(avg_2019_2021, 2),
            "freight_total_bn": round(sum(r["freight"] for r in full) / 1000, 1), "freight_years": len(full),
            "first_year": full[0]["year"],
        },
    }


def main() -> None:
    data = build()
    (HERE / "data.json").write_text(json.dumps(data, indent=1))
    print(json.dumps(data["figures"], indent=1))


if __name__ == "__main__":
    main()
