"""Botswana–South Africa trade corridor: how much of Botswana's trade runs through South Africa, and what it costs to move.

Two real, public sources:

  * UN Comtrade (public preview API): Botswana's annual imports from the world and from South Africa, 2020-2024,
    and exports for 2020-2022 (later export years could not be retrieved through the preview API). US dollars.
  * Botswana Open Stats: Statistics Botswana's monthly trade digests, parsed by my own pipeline, which split every
    month's imports into the value of the goods (FOB), the freight and the insurance paid to bring them in. Pula.

Statistics Botswana's digests don't split freight by partner country, so the freight figures are for all imports.

Measuring the corridor itself uses two more sources:

  * UN Comtrade, as reported by South Africa: every 6-digit product South Africa exported to Botswana, with its value
    and net weight (Botswana's own reports carry no weights). Downloaded chapter by chapter
    (4,405 lines for 2023) and stored by 4-digit heading in data/sa_exports_to_bw_2023_hs4.csv.
  * SAAFF's weekly Cargo Movement Update (data/border_posts.json): heavy goods vehicles per day and border times at
    the four main Botswana–South Africa border posts.

forecast.py tests whether machine-learning models forecast the monthly freight bill better than simple rules.

Run:  python build_data.py     (reads ../botswana-open-stats/trade_monthly.csv; needs numpy and scikit-learn for the forecast)
"""
from __future__ import annotations

import csv
import json
from datetime import date
from collections import defaultdict
from pathlib import Path

import forecast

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
    fc = forecast.run(months, [latest[(m, "freight")][1] for m in months], [latest[(m, "imports_fob")][1] for m in months])
    return {"years": rows, "first_month": months[0], "last_month": months[-1], "max_cif_gap": round(monthly_check, 3),
            "forecast": fc}


SA_YEAR = 2023
SA_HS4 = HERE / "data" / f"sa_exports_to_bw_{SA_YEAR}_hs4.csv"
SA_YEARS = HERE / "data" / "sa_exports_to_bw_years.json"
BORDERS = HERE / "data" / "border_posts.json"
HS4_NAMES = HERE / "data" / "hs4_names.json"
# Plain names for the headings that matter most; the rest use the official heading text, shortened.
NAMES = {
    "2710": "Fuel (almost all petrol)", "2711": "Gas (LPG)", "2713": "Bitumen", "1001": "Wheat", "1003": "Barley",
    "1005": "Maize", "1006": "Rice", "1101": "Wheat flour", "1102": "Other flour", "1103": "Meal and groats",
    "1507": "Soya oil", "1511": "Palm oil", "1512": "Sunflower oil", "1517": "Margarine", "1701": "Sugar",
    "1702": "Other sugars and syrups", "1901": "Food mixes", "1902": "Pasta", "1904": "Breakfast cereals",
    "1905": "Bread and biscuits", "2004": "Frozen prepared vegetables", "2005": "Prepared vegetables", "2009": "Fruit juice",
    "2106": "Food preparations", "2201": "Water", "2202": "Soft drinks", "2203": "Beer", "2204": "Wine",
    "2309": "Animal feed", "2814": "Ammonia", "2815": "Caustic soda", "2836": "Carbonates", "3102": "Nitrogen fertiliser",
    "3105": "Mixed fertiliser", "3401": "Soap", "3402": "Detergents", "3901": "Polyethylene", "3902": "Polypropylene",
    "3904": "PVC", "3926": "Plastic articles", "4407": "Sawn timber", "4410": "Particle board", "4411": "Fibreboard",
    "4818": "Tissue paper", "4819": "Cartons and boxes", "7314": "Wire mesh and fencing", "7610": "Aluminium structures",
    "7208": "Hot-rolled steel", "7209": "Cold-rolled steel", "7210": "Coated steel sheet", "7202": "Ferro-alloys",
    "7213": "Steel wire rod", "7214": "Steel bars", "7216": "Steel sections", "7217": "Steel wire", "7306": "Steel pipes",
    "7308": "Steel structures", "0401": "Milk and cream", "0402": "Milk powder", "0403": "Yoghurt and buttermilk",
    "0207": "Poultry", "0201": "Beef, fresh", "0202": "Beef, frozen", "0701": "Potatoes", "0703": "Onions",
    "0805": "Citrus", "0808": "Apples and pears", "1704": "Sweets", "1806": "Chocolate", "2501": "Salt",
    "2517": "Crushed stone", "2522": "Lime", "2523": "Cement", "6810": "Concrete products", "6907": "Tiles",
    "7003": "Cast glass", "7005": "Float glass", "7010": "Glass bottles and jars", "8429": "Earthmoving machinery",
    "8701": "Tractors and truck heads", "8703": "Cars", "8704": "Trucks",
}


def category(hs4: str) -> str:
    ch = int(hs4[:2])
    if ch == 27:
        return "Fuel"
    if ch <= 24:
        return "Food, drink and farm"
    if ch in (25, 44, 68, 69, 70, 72, 73, 76):
        return "Building materials and steel"
    if 28 <= ch <= 40 or ch == 48:
        return "Chemicals, fertiliser and plastics"
    if 84 <= ch <= 87:
        return "Vehicles and machinery"
    return "Other"


def cost_per_tonne(ct: dict, fr: dict) -> list:
    """Each year: South Africa's tonnes to Botswana, Botswana's freight bill on all imports, and the part of that bill
    allocated to South Africa by its share of import value. Freight per tonne is that allocation over the tonnes:
    an estimate, because the digests do not split freight by partner."""
    rows = []
    for y in json.loads(SA_YEARS.read_text())["years"]:
        imp = next((r for r in ct["imports"] if r["year"] == y["year"]), None)
        fy = next((r for r in fr["years"] if r["year"] == y["year"] and r["months"] == 12), None)
        if imp is None or fy is None:
            continue
        alloc = fy["freight"] * imp["share_pct"] / 100
        rows.append({"year": y["year"], "tonnes": y["tonnes"], "usd": y["usd"], "categories": y["categories"],
                     "cement": y["cement"], "fuel_2710": y["fuel_2710"], "maize": y["maize"],
                     "estimated_weight_value_pct": round(100 * y["est_usd"] / y["usd"], 1),
                     # South Africa's export records against Botswana's import records, same year
                     "mirror_match_pct": round(100 * y["usd"] / imp["south_africa_usd"], 1),
                     "freight_bill_pula_m": fy["freight"], "za_value_share_pct": imp["share_pct"],
                     "za_freight_pula_m": round(alloc, 1),
                     "freight_per_tonne_pula": round(alloc * 1e6 / y["tonnes"]),
                     "freight_per_tonne_all_pula": round(fy["freight"] * 1e6 / y["tonnes"])})
    return sorted(rows, key=lambda r: r["year"])


def corridor(ct: dict, fr: dict) -> dict:
    """Measure the corridor from South Africa's own export records. Botswana's reports to UN Comtrade carry no weights,
    so the mirror flow (South Africa's exports to Botswana, with net weight) is the only complete source of tonnes.
    The download was 6-digit; it is stored by 4-digit heading, with small headings pooled per chapter ("27xx")."""
    official = json.loads(HS4_NAMES.read_text())
    year = SA_YEAR
    heads, est_usd, zero_usd = [], 0.0, 0.0
    with open(SA_HS4) as f:
        for r in csv.DictReader(f):
            heads.append({"hs4": r["hs4"], "value_usd": float(r["usd"]), "tonnes": float(r["tonnes"])})
            est_usd += float(r["est_usd"]); zero_usd += float(r["zero_wt_usd"])
    total_usd = sum(h["value_usd"] for h in heads)
    rows = [h for h in heads if h["tonnes"] > 0]
    for r in rows:
        pooled = r["hs4"].endswith("xx")
        r["pooled"] = pooled
        r["name"] = (f"Other goods, chapter {r['hs4'][:2]}" if pooled else NAMES.get(r["hs4"]) or official.get(r["hs4"], r["hs4"]))
        r["category"] = category(r["hs4"])
        r["usd_per_tonne"] = round(r["value_usd"] / r["tonnes"])
        r["tonnes"] = round(r["tonnes"], 1)
        r["value_usd"] = round(r["value_usd"])
    rows.sort(key=lambda r: -r["tonnes"])
    cats = {}
    for r in rows:
        c = cats.setdefault(r["category"], {"category": r["category"], "tonnes": 0.0, "value_usd": 0.0})
        c["tonnes"] += r["tonnes"]; c["value_usd"] += r["value_usd"]
    tonnes = sum(r["tonnes"] for r in rows)
    za = next(r for r in ct["imports"] if r["year"] == year)
    freight = next(r for r in fr["years"] if r["year"] == year)
    b = json.loads(BORDERS.read_text())
    b["week_ending_text"] = date.fromisoformat(b["week_ending"]).strftime("%-d %B %Y")
    north = sum(p["north"]["hgv_per_day"] for p in b["posts"])
    south = sum(p["south"]["hgv_per_day"] for p in b["posts"])
    hours = sum(p[d]["hgv_per_day"] * p[d]["median_h"] for p in b["posts"] for d in ("north", "south"))
    by_year = cost_per_tonne(ct, fr)
    first, last = by_year[0], by_year[-1]
    change = {"from": first["year"], "to": last["year"],
              "freight_bill_pct": round(100 * (last["freight_bill_pula_m"] / first["freight_bill_pula_m"] - 1), 1),
              "tonnes_pct": round(100 * (last["tonnes"] / first["tonnes"] - 1), 1),
              "per_tonne_pct": round(100 * (last["freight_per_tonne_pula"] / first["freight_per_tonne_pula"] - 1), 1)}
    return {
        "year": year, "years": by_year, "change": change,
        "value_total_usd": round(total_usd),
        "value_with_weight_pct": round(100 * (total_usd - zero_usd) / total_usd, 1),
        "estimated_weight_value_pct": round(100 * est_usd / total_usd, 1), "headings": rows, "categories": sorted(cats.values(), key=lambda c: -c["tonnes"]),
        "tonnes_measured": round(tonnes),
        # South Africa's recorded exports against Botswana's recorded imports from South Africa, same year.
        "value_coverage_pct": round(100 * total_usd / za["south_africa_usd"], 1),
        "coverage_gap_pct": round(abs(100 * total_usd / za["south_africa_usd"] - 100), 1),
        "n_headings": sum(1 for r in rows if not r["pooled"]), "za_share_pct": za["share_pct"],
        # From the 6-digit download: 2710 12 (petrol and other light oils) 1,156,398 t; 2710 19 (diesel and heavier oils) 2,899 t.
        "petrol_tonnes": 1156398, "diesel_tonnes": 2899,
        "fuel_cement_share_pct": round(100 * sum(r["tonnes"] for r in rows if r["hs4"][:2] == "27" or r["hs4"] == "2523") / tonnes, 1),
        "freight_bill_pula_m": freight["freight"],
        # Freight allocated to South Africa by its share of import value: an estimate, labelled as such on the page.
        "corridor_freight_pula_m": round(freight["freight"] * za["share_pct"] / 100, 1),
        "borders": b, "north_hgv_per_day": north, "south_hgv_per_day": south, "truck_hours_per_day": round(hours),
        "benchmark": {"text": "Martin's Drift border post clears 400 to 450 trucks a day, much of it transit traffic to Zambia and beyond",
                      "low": 400, "high": 450, "source": "https://sadc.int/latest-news/martins-drift-border-post-enhances-regional-trade-efficiency"},
    }


def build() -> dict:
    ct, fr = comtrade(), freight()
    cor = corridor(ct, fr)
    full = [r for r in fr["years"] if r["months"] == 12]
    imp = ct["imports"]
    last = full[-1]
    avg_2019_2021 = sum(r["freight_share_pct"] for r in full if 2019 <= r["year"] <= 2021) / 3
    return {
        "comtrade": ct, "freight": fr, "corridor": cor,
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
