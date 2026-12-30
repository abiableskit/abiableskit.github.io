"""Build data.json for the Botswana Economy Monitor.

Everything comes from files the site already publishes and checks:
  ../botswana-open-stats/data.json         CPI, contributions, trade and GDP, built from the Open Stats pipeline
  ../botswana-open-stats/trade_monthly.csv freight and imports by month (latest published value of each month)
  ../insights/fuel-routes/data/            fuel imports by origin (UN Comtrade)

The "what changed" panel is written by rules, not by hand: each indicator's latest move is compared with how much
it usually moves, and the biggest moves are described first.

    python build_data.py
"""
from __future__ import annotations

import csv
import json
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).parent
OS = HERE.parent / "botswana-open-stats"
OUT = HERE / "data.json"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def long(ym: str) -> str:
    if "-Q" in ym:
        return f"{ym[-2:]} {ym[:4]}"
    return f"{MONTHS[int(ym[5:7]) - 1]} {ym[:4]}"


def latest_csv(path: Path) -> dict:
    """Latest published value for each (month, measure)."""
    out = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            k = (r["month"], r["measure"])
            if k not in out or r["release"] > out[k][0]:
                out[k] = (r["release"], float(r["value"]))
    return {k: v[1] for k, v in out.items()}


def rolling(values: list[float | None], n: int = 12) -> list[float | None]:
    out = []
    for i in range(len(values)):
        w = values[max(0, i - n + 1): i + 1]
        out.append(sum(w) if len(w) == n and None not in w else None)
    return out


def ratio(a, b, scale=100.0):
    return [round(scale * x / y, 2) if x is not None and y else None for x, y in zip(a, b)]


def tail(months, values, n):
    pairs = [(m, v) for m, v in zip(months, values) if v is not None]
    return {"months": [m for m, _ in pairs[-n:]], "values": [v for _, v in pairs[-n:]]}


def typical_move(values: list[float]) -> float:
    """Median absolute change between consecutive points: what a normal month looks like."""
    ch = [abs(b - a) for a, b in zip(values, values[1:])]
    return st.median(ch) or 1e-9


def indicator(key, label, unit, months, values, spark_n, decimals, why, source, kind="monthly", higher_is="neutral", say=None):
    pts = [(m, v) for m, v in zip(months, values) if v is not None]
    hist = [v for _, v in pts]
    (m1, v1), (m0, v0) = pts[-1], pts[-2]
    move = v1 - v0
    t = typical_move(hist)
    rank_hi = sum(1 for v in hist if v > v1)
    return {
        "key": key, "label": label, "say": say or label, "unit": unit, "kind": kind, "decimals": decimals,
        "latest": round(v1, decimals), "latest_period": m1, "latest_label": long(m1),
        "previous": round(v0, decimals), "previous_label": long(m0), "change": round(move, decimals + 1),
        "typical_move": round(t, decimals + 1), "size": round(abs(move) / t, 1),
        "highest_since": None if rank_hi else pts[0][0],
        "highest_since_label": None if rank_hi else long(pts[0][0]),
        "series_start": pts[0][0], "spark": tail(months, values, spark_n),
        "why": why, "source": source, "higher_is": higher_is,
    }


def describe(i: dict) -> str:
    """One plain-English sentence about the latest move."""
    u, d = i["unit"], i["decimals"]
    fmt = {"%": lambda x: f"{x:.{d}f}%", "P bn": lambda x: f"P{x:.{d}f} bn",
           "points": lambda x: f"{x:.{d}f} points"}[u]
    pts = " points" if u in ("%", "points") else ""
    if i["key"] == "balance":
        wider = i["change"] < 0
        s = (f"The trade deficit over the last 12 months {'widened' if wider else 'narrowed'} to P{abs(i['latest']):.{d}f} bn "
             f"in {i['latest_label']}, from P{abs(i['previous']):.{d}f} bn.") if i["latest"] < 0 else \
            f"The trade balance over the last 12 months was P{i['latest']:.{d}f} bn in {i['latest_label']}."
    elif abs(i["change"]) < 10 ** -d / 2:
        s = f"{i['say']} held at {fmt(i['latest'])} in {i['latest_label']}."
    else:
        verb = "rose" if i["change"] > 0 else "fell"
        diff = f"{abs(i['change']):.{d}f}{pts}" if u in ("%", "points") else fmt(abs(i["change"]))
        s = f"{i['say']} {verb} to {fmt(i['latest'])} in {i['latest_label']}, from {fmt(i['previous'])} ({diff})."
    if i["size"] >= 2:
        s += f" That is about {i['size']:.0f} times a typical {'quarter' if i['kind'] == 'quarterly' else 'month'}'s move."
    if i["highest_since"]:
        s += f" It is the highest since the series begins in {i['highest_since_label']}."
    return s


def build() -> dict:
    d = json.loads((OS / "data.json").read_text())
    tm = latest_csv(OS / "trade_monthly.csv")
    srcs = {
        "cpi": "../botswana-open-stats/#drivers", "trade": "../botswana-open-stats/#trade",
        "gdp": "../botswana-open-stats/#gdp", "fuel": "../insights/fuel-routes/",
    }
    months = d["months"]
    inds = []

    infl = d["series"]["all_items"]["inflation"]
    inds.append(indicator("inflation", "Inflation", "%", months, infl, 36, 1,
                          "Sets the cost of living and the Bank of Botswana's interest rate decisions.", srcs["cpi"],
                          higher_is="bad"))

    g = d["groups"]
    tr = g["bands"]["transport"]
    inds.append(indicator("transport", "Transport's part of inflation", "points", g["months"], tr, 36, 1,
                          "Shows how much of inflation comes from fuel and fares, which are regulated, rather than from wider demand.",
                          srcs["cpi"], higher_is="bad"))

    imp = d["series"]["imported_tradeables"]["inflation"]
    inds.append(indicator("imported", "Imported inflation", "%", months, imp, 36, 1,
                          "Prices of goods bought from abroad, mostly through South Africa: the part of inflation Botswana imports.",
                          srcs["cpi"], higher_is="bad"))

    tmonths = d["trade"]["months"]
    mon = d["trade"]["monthly"]
    dia12, tot12 = rolling(mon["diamond_exports"]), rolling(mon["total_exports"])
    inds.append(indicator("diamonds", "Diamonds' share of exports, last 12 months", "%", tmonths, ratio(dia12, tot12),
                          36, 1, "The economy's dependence on one product. Lower means more diversified, or a weak diamond market.",
                          srcs["trade"], say="Diamonds' share of exports over the last 12 months"))

    bal12 = [round(x / 1000, 2) if x is not None else None for x in rolling(mon["trade_balance"])]
    inds.append(indicator("balance", "Trade balance, last 12 months", "P bn", tmonths, bal12, 36, 1,
                          "Exports minus imports. A deficit drains foreign reserves, which back the pula.", srcs["trade"],
                          higher_is="good"))

    nd12 = [round(x / 1000, 2) if x is not None else None for x in rolling(mon["non_diamond_exports"])]
    inds.append(indicator("non_diamond", "Exports other than diamonds, last 12 months", "P bn", tmonths, nd12, 36, 1,
                          "Copper, beef, soda ash and everything else Botswana sells: the exports a post-diamond economy needs to grow.",
                          srcs["trade"], higher_is="good", say="Exports other than diamonds over the last 12 months"))
    im12b = [round(x / 1000, 2) if x is not None else None for x in rolling(mon["imports_cif"])]
    inds.append(indicator("imports", "Imports, last 12 months", "P bn", tmonths, im12b, 36, 1,
                          "What Botswana buys from abroad, at the border. Rising imports with flat exports widen the deficit.",
                          srcs["trade"], say="Imports over the last 12 months"))

    fm = sorted({m for m, k in tm if k == "freight"})
    fr12 = rolling([tm.get((m, "freight")) for m in fm])
    im12 = rolling([tm.get((m, "imports_cif")) for m in fm])
    inds.append(indicator("freight", "Freight's share of the import bill, last 12 months", "%", fm, ratio(fr12, im12), 48, 2,
                          "What Botswana pays to bring goods in. A landlocked country pays it on almost everything it imports.",
                          srcs["fuel"], higher_is="bad", say="Freight's share of the import bill over the last 12 months"))

    gd = d["gdp"]
    q = gd["quarters"]
    inds.append(indicator("gdp", "Real GDP growth, year on year", "%", q, gd["gdp_growth"], 16, 1,
                          "The broadest measure of the economy. In Botswana it moves almost in step with mining.", srcs["gdp"],
                          kind="quarterly", higher_is="good", say="Real GDP growth"))
    inds.append(indicator("non_mining", "Growth outside mining, year on year", "%", q, gd["non_mining_growth"], 16, 1,
                          "The part of the economy that employs most people, without the swings of diamond sales.", srcs["gdp"],
                          kind="quarterly", higher_is="good", say="Growth outside mining"))

    fuel = json.loads((HERE.parent / "insights" / "fuel-routes" / "data" / "fuel_by_origin.json").read_text())
    fyears, fshare, fnam, fmoz = [], [], [], []
    for y, r in sorted(fuel["years"].items()):
        if y in fuel.get("known_errors", {}):
            continue
        total = r["0"][1] or sum(v[1] for p, v in r.items() if p != "0" and v[1])
        fyears.append(y)
        share = lambda code: round(100 * (r.get(code) or [0, 0])[1] / total, 2) if (r.get(code) or [0, 0])[1] else 0.0
        fshare.append(share("710")); fnam.append(share("516")); fmoz.append(share("508"))

    for i in inds:
        i["sentence"] = describe(i)
    moved = sorted(inds, key=lambda i: -i["size"])
    changed = [i["sentence"] for i in moved[:4]]
    for i in inds:
        if i["highest_since"] and i["sentence"] not in changed:
            changed.append(i["sentence"])

    by = {i["key"]: i for i in inds}
    readings = []
    g_, nm = by["gdp"], by["non_mining"]
    if g_["latest"] - nm["latest"] >= 3:
        readings.append(f"Growth in {g_['latest_label']} came from mining: the economy grew {g_['latest']:.1f}%, but outside mining "
                        f"it {'shrank' if nm['latest'] < 0 else 'grew only'} {abs(nm['latest']):.1f}%. Mining is about 1% of jobs, "
                        "so this growth will do little for unemployment.")
    elif nm["latest"] - g_["latest"] >= 3:
        readings.append(f"Mining held growth back in {g_['latest_label']}: outside mining the economy grew {nm['latest']:.1f}%, "
                        f"against {g_['latest']:.1f}% overall.")
    t_, inf = by["transport"], by["inflation"]
    if inf["latest"] > 0:
        share = 100 * t_["latest"] / inf["latest"]
        readings.append(f"Transport accounts for {t_['latest']:.1f} of the {inf['latest']:.1f} points of inflation ({share:.0f}%). "
                        + ("Most of today's inflation follows fuel and fares, which are regulated, so it can fall quickly when "
                           "pump prices are cut." if share >= 40 else "Inflation is now broader than fuel and fares."))
    nt = d["series"]["non_tradeables"]["inflation"][-1]
    im = by["imported"]
    if im["latest"] - nt >= 2:
        readings.append(f"Imported prices are rising faster than local ones ({im['latest']:.1f}% against {nt:.1f}% for goods and "
                        "services that aren't traded), so the cost of goods coming in, including through South Africa, is "
                        "driving prices.")
    dia = by["diamonds"]
    d12, n12 = rolling(mon["diamond_exports"]), rolling(mon["non_diamond_exports"])
    if len(d12) > 12 and d12[-13] and n12[-13]:
        dch, nch = 100 * (d12[-1] / d12[-13] - 1), 100 * (n12[-1] / n12[-13] - 1)
        yr = 100 * d12[-13] / (d12[-13] + n12[-13])
        why = ("diamond sales fell" if dch < 0 else "diamond sales grew") + f" {abs(dch):.0f}% while other exports " + \
              ("grew" if nch >= 0 else "fell") + f" {abs(nch):.0f}%"
        readings.append(f"Diamonds made up {dia['latest']:.0f}% of exports over the last 12 months, against {yr:.0f}% a year "
                        f"earlier: {why}.")

    readings.append(
        "Freight's share of the import bill has been rising since 2021 and stayed high after fuel imports shifted to Namibia "
        "and Mozambique in 2024: the new routes diversified supply, with no sign yet of lower freight costs (see the fuel-routes analysis)."
        if by["freight"]["latest"] >= 4.3 else
        "Freight's share of the import bill has eased back towards its long-run level of about 4%.")

    return {
        "updated": {"cpi": long(months[-1]), "trade": long(tmonths[-1]), "freight": long(fm[-1]), "gdp": long(q[-1])},
        "changed": changed,
        "readings": readings,
        "indicators": inds,
        "fuel": {"years": fyears, "south_africa_share": fshare, "namibia_share": fnam, "mozambique_share": fmoz, "source": srcs["fuel"],
                 "why": "Where Botswana's fuel comes from. Less from South Africa means more routes if one fails."},
        "nowcast": nowcast_tile(d["nowcast"]),
    }


def nowcast_tile(nc: dict) -> dict:
    """The live nowcast or, when GDP has caught up with the trade digests, the last one next to the official figure."""
    source = "../botswana-open-stats/#nowcast"
    if nc["live"]:
        v = nc["live"]
        return {"live": True, "quarter": v["quarter"], "value": v["nowcast"], "low": v["likely_low"], "high": v["likely_high"],
                "last_quarter": v["last_published_quarter"], "last_value": v["last_published_growth"], "source": source}
    r = nc["backtest"][-1]
    return {"live": False, "quarter": r["quarter"], "value": r["nowcast"], "actual": r["actual_first"], "source": source}


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, indent=1))
    print("\n".join(data["changed"]))
    if "-v" in sys.argv:
        print(json.dumps(data["updated"]))
