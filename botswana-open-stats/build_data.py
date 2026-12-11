"""Build data.json for the Botswana Open Stats page from the pipeline's published CPI and trade outputs.

The numbers come from github.com/abiableskit/botswana-open-stats (`python -m bwstats cpi` and
`python -m bwstats trade`), which read every monthly release, check it against the agency's own
figures and write data/open/series/. This script only
reshapes those outputs for the page and computes the figures the text quotes, so nothing on the
page is typed in by hand.

    python build_data.py [path/to/botswana-open-stats/data/open/series]
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Projects/botswana-open-stats/data/open/series"
OUT = Path(__file__).with_name("data.json")
MEASURES = ["all_items", "non_tradeables", "domestic_tradeables", "imported_tradeables", "all_tradeables"]


def load():
    rows = list(csv.DictReader(open(SRC / "cpi_monthly.csv")))
    checks = json.loads((SRC / "cpi_checks.json").read_text())
    return rows, checks


MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
               "October", "November", "December"]


def long(ym: str) -> str:
    return f"{MONTH_NAMES[int(ym[5:]) - 1]} {ym[:4]}"


def caught(checks: dict) -> list[str]:
    """Plain-English list of what the checks found, written from the check report."""
    c = checks["checks"]
    out = []
    problems = c["arithmetic"].get("problems", [])
    # A wrong index breaks its own month and the month a year later: report it once, by its first month.
    seen = set()
    for g in problems:
        y, m = g["month"].split("-")
        if (f"{int(y) - 1}-{m}", g["measure"]) in seen:
            continue
        seen.add((g["month"], g["measure"]))
        corrected = [r for r in c["agreement_between_releases"]["examples"] if r["month"] == g["month"] and r["measure"] == g["measure"]]
        text = (f"A wrong {g['measure'].replace('_', ' ')} index for {long(g['month'])} was printed in {g['releases']} releases, "
                f"{long(g['first_release'])} to {long(g['last_release'])}: it contradicts the published inflation rate")
        if corrected:
            text += ". Later releases corrected it, and the series uses the corrected value"
        out.append(text)
    for m in c["pdf_vs_same_release_excel"]["mislinked"][:3]:
        out.append(f"The Excel link beside the {long(m['release'])} release opens the tables for {long(m['workbook_ends'])}")
    rev = c["agreement_between_releases"]
    con = c.get("contributions_add_up_to_inflation") or {}
    if con.get("agency_table_months_off"):
        out.append(f"The agency's table of what each group contributed to inflation doesn't add up to its own inflation rate in "
                   f"{con['agency_table_months_off']} months ({long(con['agency_table_first_off'])} to "
                   f"{long(con['agency_table_last_off'])}), by up to {con['agency_table_largest_gap']:.2f} points. This page "
                   "recomputes contributions from the group indices and weights, which do add up")
    out.append(f"Only {rev['revised']} of {rev['values_published_more_than_once']:,} restated values were ever revised between releases")
    if checks["not_parsed"]:
        out.append(f"{len(checks['not_parsed'])} releases ({', '.join(long(m) for m in checks['not_parsed'][:4])}) print the table as an "
                   "image, so it can't be read without OCR; every month they cover is restated in other releases")
    return out


# Spending groups shown on the page: the three that move inflation most, then everything else.
BANDS = {"transport": ["transport"], "food_drink": ["food", "alcohol_tobacco"], "housing": ["housing_utilities"]}


def group_data(months_all: list[str], idx_all: list) -> tuple[dict, dict, dict]:
    """Contributions by band (from the pipeline's recomputed contributions), the price-jump breakdown, and the
    inputs for the page's what-if tool."""
    contrib = list(csv.DictReader(open(SRC / "cpi_contributions.csv")))
    groups = list(csv.DictReader(open(SRC / "cpi_groups.csv")))
    weights = json.loads((SRC / "cpi_checks.json").read_text())["group_weights"]
    months = sorted({r["month"] for r in contrib})
    pts = {(r["month"], r["group"]): float(r["points"]) for r in contrib}
    gi = {(r["month"], r["group"]): float(r["index"]) for r in groups}
    in_band = {g for gs in BANDS.values() for g in gs}
    allg = sorted({r["group"] for r in contrib})
    bands = {b: [round(sum(pts[(m, g)] for g in gs), 3) for m in months] for b, gs in BANDS.items()}
    bands["other"] = [round(sum(pts[(m, g)] for g in allg if g not in in_band), 3) for m in months]

    # The largest one-month jump: how much of it came from each group (weight x change in the group's index,
    # as a share of the all-items index the month before; these add up to the all-items change).
    jumps = [(gi[(m, "all_items")] / gi[(p, "all_items")] - 1, m, p) for p, m in zip(months_all, months_all[1:])
             if (m, "all_items") in gi and (p, "all_items") in gi and m >= "2019-01"]
    _, jm, jp = max(jumps)
    total_w = sum(weights[g] for g in allg)
    month_pts = {g: 100 * weights[g] * (gi[(jm, g)] - gi[(jp, g)]) / (total_w * gi[(jp, "all_items")]) for g in allg}
    last = months[-1]
    tr_share = weights["transport"] * gi[(last, "transport")] / (total_w * gi[(last, "all_items")])
    # Typical monthly rise: the average over the last five years.
    n = len(idx_all) - 1
    typical = 100 * ((idx_all[n] / idx_all[n - 60]) ** (1 / 60) - 1)
    figs = {
        "jump_transport_pct": round(100 * (gi[(jm, "transport")] / gi[(jp, "transport")] - 1), 1),
        "jump_transport_points": round(month_pts["transport"], 1),
        "jump_total_points": round(sum(month_pts.values()), 1),
        "transport_weight": round(weights["transport"], 1),
        "latest_transport_points": round(pts[(last, "transport")], 1),
        "latest_food_points": round(bands["food_drink"][-1], 1),
        "contrib_from": months[0],
        "typical_monthly_rise": round(typical, 2),
    }
    scenario = {"index": idx_all[-12:], "months": months_all[-12:], "transport_share": round(tr_share, 4),
                "typical_monthly_rise": round(typical, 3)}
    return {"months": months, "bands": bands}, figs, scenario


def trade_data() -> dict | None:
    """Monthly trade from the pipeline's trade series (`python -m bwstats trade`): totals by year, the diamond
    split, the figures the text quotes, and the check results. None if the trade series hasn't been built."""
    if not (SRC / "trade_monthly.csv").exists():
        return None
    rows = list(csv.DictReader(open(SRC / "trade_monthly.csv")))
    report = json.loads((SRC / "trade_checks.json").read_text())
    c = report["checks"]
    v = {(r["month"], r["measure"]): float(r["value"]) for r in rows}
    months = sorted({r["month"] for r in rows})
    keep = ["imports_cif", "total_exports", "trade_balance", "diamond_exports", "non_diamond_exports", "re_exports"]
    monthly = {me: [v.get((m, me)) for m in months] for me in keep}

    # Calendar-year totals; the last year is marked partial if it has fewer than twelve months.
    years = sorted({m[:4] for m in months})
    yearly = {"years": years, "months_in_year": [sum(m[:4] == y for m in months) for y in years]}
    for me in keep:
        yearly[me] = [round(sum(v[(m, me)] for m in months if m[:4] == y), 1) for y in years]
    share = [round(100 * d / t, 1) for d, t in zip(yearly["diamond_exports"], yearly["total_exports"])]
    yearly["diamond_share"] = share
    full = [i for i, n in enumerate(yearly["months_in_year"]) if n == 12]
    last_full, cur = full[-1], len(years) - 1

    # Consecutive years of deficit up to the latest full year.
    deficit_from = None
    for i in reversed(full):
        if yearly["trade_balance"][i] >= 0:
            break
        deficit_from = years[i]
    peak = max(full, key=lambda i: share[i])
    nd_low = min((i for i in full if years[i] >= "2017"), key=lambda i: yearly["non_diamond_exports"][i])
    rx_recent = max(yearly["re_exports"][i] for i in full if years[i] >= "2018")
    last = months[-1]
    bn = lambda x: round(x / 1000, 1)  # million pula -> billion pula
    figures = {
        "latest_month": last,
        "latest_imports": v[(last, "imports_cif")], "latest_exports": v[(last, "total_exports")],
        "latest_balance": v[(last, "trade_balance")], "latest_diamonds": v[(last, "diamond_exports")],
        "latest_non_diamond": v[(last, "non_diamond_exports")],
        "share_peak_year": years[peak], "share_peak": share[peak],
        "last_full_year": years[last_full], "share_last_full": share[last_full],
        "cur_year": years[cur], "cur_months": yearly["months_in_year"][cur], "share_cur": share[cur],
        "cur_to_month": last,
        "nd_low_year": years[nd_low], "nd_low_bn": bn(yearly["non_diamond_exports"][nd_low]),
        "nd_last_full_bn": bn(yearly["non_diamond_exports"][last_full]),
        "nd_growth_x": round(yearly["non_diamond_exports"][last_full] / yearly["non_diamond_exports"][nd_low], 1),
        "deficit_from": deficit_from,
        "deficit_last_full_bn": bn(-yearly["trade_balance"][last_full]),
        "re_exports_2012_16_bn": [bn(min(yearly["re_exports"][i] for i in full if years[i] <= "2016")),
                                  bn(max(yearly["re_exports"][i] for i in full if years[i] <= "2016"))],
        "re_exports_recent_max_bn": bn(rx_recent),
    }

    ag = c["agreement_between_releases"]
    rs = ag["revision_summary"]
    checks = {
        "identities": {k: c["row_identities"][k] for k in ("rows", "failures")},
        "subtotals": {k: c["subtotals"][k] for k in ("checked", "failures")},
        "agreement": {k: ag[k] for k in ("values_published_more_than_once", "revised")}
                     | {"imports_median": rs["imports_cif"]["median_abs_revision_pct"],
                        "imports_settle": rs["imports_cif"]["median_months_to_settle"],
                        "exports_median": rs["total_exports"]["median_abs_revision_pct"],
                        "exports_settle": rs["total_exports"]["median_months_to_settle"]},
        "table_a": {k: c["agency_revision_tables"][k] for k in ("digests_with_table_a", "compared", "mismatches")},
        "excel_same_release": {k: c["pdf_vs_same_release_excel"][k] for k in ("workbooks", "compared", "mismatches")},
        "excel_series": {k: (c["series_vs_newest_excel"] or {}).get(k) for k in ("compared", "mismatches")},
    }
    pipeline = {k: report[k] for k in ("releases_found", "releases_parsed", "observations", "first_month", "last_month")}
    pipeline["blank_cells_rebuilt"] = len(report["blank_cells_rebuilt"])
    return {"months": months, "monthly": monthly, "yearly": yearly, "figures": figures, "checks": checks,
            "pipeline": pipeline, "caught": trade_caught(report)}


def trade_caught(report: dict) -> list[str]:
    """What the trade checks found, in plain English, from the check report."""
    c = report["checks"]
    out = []
    seen = set()
    for r in c["agreement_between_releases"]["largest_revisions"]:
        if r["measure"] != "total_exports" or r["month"] in seen:
            continue
        seen.add(r["month"])
        vals = list(r["by_release"].items())
        out.append(f"{long(r['month'])} exports were first printed as {vals[0][1]:,.1f} million pula; later digests raised them "
                   f"to {vals[-1][1]:,.1f} million")
        if len(seen) == 2:
            break
    for p in c["row_identities"]["problems"]:
        if p["identity"].startswith("balance") and p["releases"] > 1 and len(p["row"]) == 7:
            out.append(f"The {long(p['row'])} trade balance is printed as {p['printed']:,.1f} in {p['releases']} digests, but "
                       f"exports minus imports is {p['from_parts']:,.1f}")
            break
    ta = c["agency_revision_tables"]["examples"]
    same = [e for e in ta if e["measure"] == "trade_balance"]
    if len(same) >= 2 and same[0]["table_a"] == same[1]["table_a"]:
        out.append(f"The {long(same[0]['release'])} digest's revision table prints the same balance, {same[0]['table_a']:,.1f}, "
                   f"for both {long(same[0]['month'])} and {long(same[1]['month'])}")
    bad = {k: w for k, w in c["pdf_vs_same_release_excel"]["by_workbook"].items() if w["mismatches"]}
    if bad:
        n = sum(w["mismatches"] for w in bad.values())
        out.append(f"All {n} differences between a digest and its own workbook are in the diamond table of the "
                   f"{' and '.join(long(k) for k in bad)} digests; the workbook figures match the digest's own HS-code detail")
    for note in c["pdf_vs_same_release_excel"].get("notes", []):
        if any("in pula" in t for t in note["notes"]):
            out.append(f"The {long(note['workbook'])} workbook gives its main table in pula rather than million pula; "
                       "the parser detects the scale and converts it")
    if report["blank_cells_rebuilt"]:
        out.append(f"{len(report['blank_cells_rebuilt'])} blank cells were rebuilt from the table's own identities "
                   "(imports, exports and balance must add up)")
    return out


# ---------------------------------------------------------------- more series and analyses

def cpi_chain() -> dict[str, float]:
    """One all-items index (December 2018 = 100) for every month, chaining the older bases at their overlap."""
    by: dict[str, dict[str, float]] = {}
    for r in csv.DictReader(open(SRC / "cpi_monthly.csv")):
        if r["measure"] == "all_items" and r["index"]:
            by.setdefault(r["base"], {})[r["month"]] = float(r["index"])
    out = dict(by.get("2018-12", {}))
    for base in ("2016-09", "2006-09"):
        older = by.get(base, {})
        link = min((m for m in older if m in out), default=None)
        if not link:
            continue
        f = out[link] / older[link]
        for m, v in older.items():
            out.setdefault(m, v * f)
    return out


def real_trade(t: dict) -> dict:
    """Exports and imports by year in pula of the latest month, deflated by the all-items CPI."""
    idx = cpi_chain()
    months, last = t["months"], t["months"][-1]
    if last not in idx:
        last = max(m for m in months if m in idx)
    factor = [round(idx[last] / idx[m], 4) if m in idx else None for m in months]
    years = t["yearly"]["years"]
    out = {"prices_of": last, "factor": factor}
    for me in ("total_exports", "imports_cif", "diamond_exports", "non_diamond_exports", "trade_balance"):
        vals = t["monthly"][me]
        out[me] = [round(sum(v * f for m, v, f in zip(months, vals, factor) if m[:4] == y and f), 1) for y in years]
    return out


GROUP_SHOW = ["diamonds", "copper", "machinery", "salt_soda_ash", "meat", "live_cattle"]
GROUP_NAMES = {"diamonds": "Diamonds", "copper": "Copper (and nickel)", "machinery": "Machinery and electrical",
               "salt_soda_ash": "Salt and soda ash", "meat": "Meat", "live_cattle": "Live cattle", "rest": "Everything else"}


def products() -> dict | None:
    """Exports by commodity group per year (complete years only, plus the current year so far), and
    destinations over the last twelve months that have a checked partner table."""
    if not (SRC / "trade_exports_by_group.csv").exists():
        return None
    from collections import defaultdict
    rows = list(csv.DictReader(open(SRC / "trade_exports_by_group.csv")))
    val = defaultdict(float)
    months_in = defaultdict(set)
    for r in rows:
        val[(r["month"][:4], r["group"])] += float(r["value"])
        months_in[r["month"][:4]].add(r["month"])
    years = [str(y) for y in range(int(min(months_in)), int(max(months_in)) + 1)]  # incomplete years are drawn faded
    by = {g: [round(val[(y, g)], 1) for y in years] for g in GROUP_SHOW}
    by["rest"] = [round(val[(y, "total")] - sum(by[g][i] for g in GROUP_SHOW), 1) for i, y in enumerate(years)]
    total = [round(val[(y, "total")], 1) for y in years]
    last_full = max(y for y in years if len(months_in[y]) == 12)
    i_full = years.index(last_full)
    copper_years = [y for y in years if len(months_in[y]) == 12 and val[(y, "copper")] < 100]
    figures = {
        "last_full_year": last_full,
        "copper_last_full_bn": round(by["copper"][i_full] / 1000, 1),
        "copper_share_last_full": round(100 * by["copper"][i_full] / total[i_full], 1),
        "copper_gap": f"{copper_years[0]} to {copper_years[-1]}" if copper_years else None,
        "cur_year": years[-1], "cur_months": len(months_in[years[-1]]),
        "copper_share_cur": round(100 * by["copper"][-1] / total[-1], 1),
    }

    partners = None
    if (SRC / "trade_exports_by_partner.csv").exists():
        prow = list(csv.DictReader(open(SRC / "trade_exports_by_partner.csv")))
        pm = sorted({r["month"] for r in prow})
        last12 = [m for m in pm if m > f"{int(pm[-1][:4]) - 1}{pm[-1][4:]}"]
        tot = defaultdict(float)
        for r in prow:
            if r["month"] in last12 and r["region"].lower() == "false":
                tot[r["partner"]] += float(r["value"])
        allv = sum(float(r["value"]) for r in prow if r["month"] in last12 and (r["partner"].lower().startswith("total") or r["partner"].lower() == "world"))
        top = sorted(tot.items(), key=lambda kv: -kv[1])[:8]
        partners = {"months": last12, "total": round(allv, 1),
                    "top": [{"name": n, "value": round(v, 1), "share": round(100 * v / allv, 1)} for n, v in top]}
    return {"years": years, "months_in_year": [len(months_in[y]) for y in years], "groups": by, "total": total,
            "names": GROUP_NAMES, "figures": figures, "partners": partners}


def revisions() -> dict | None:
    if not (SRC / "revisions_by_age.csv").exists():
        return None
    rows = list(csv.DictReader(open(SRC / "revisions_by_age.csv")))
    out = {}
    for r in rows:
        k = f"{r['series']}.{r['measure']}"
        s = out.setdefault(k, {"unit": r["unit"], "months": int(r["months"]), "within_1": [], "median": []})
        s["within_1"].append(round(100 * float(r["share_within_1"]), 1))
        s["median"].append(float(r["median_abs_gap"]))
    summary = json.loads((SRC / "revisions.json").read_text())
    return {"series": out, "summary": summary}


def gdp_data() -> dict | None:
    if not (SRC / "gdp_quarterly.csv").exists():
        return None
    rows = list(csv.DictReader(open(SRC / "gdp_quarterly.csv")))
    report = json.loads((SRC / "gdp_checks.json").read_text())
    # Levels on one price base only (the newest covers 2006 on); growth never mixes bases.
    newest = max(r["base"] for r in rows)
    lv = {(r["period"], r["measure"]): float(r["value"]) for r in rows if r["base"] == newest}
    qs = sorted({r["period"] for r in rows if "-Q" in r["period"]}, key=lambda q: (int(q[:4]), int(q[-1])))

    def yoy(q, me):
        prev = f"{int(q[:4]) - 1}{q[4:]}"
        a, b = lv.get((q, me)), lv.get((prev, me))
        return round(100 * (a / b - 1), 2) if a and b else None

    def nonmining(q):
        return lv[(q, "gdp")] - lv[(q, "mining")] if (q, "gdp") in lv and (q, "mining") in lv else None
    quarters = [q for q in qs if yoy(q, "gdp") is not None]
    nm = {q: nonmining(q) for q in qs}
    nm_growth = []
    for q in quarters:
        prev = f"{int(q[:4]) - 1}{q[4:]}"
        nm_growth.append(round(100 * (nm[q] / nm[prev] - 1), 2) if nm.get(q) and nm.get(prev) else None)
    annual = sorted({r["period"] for r in rows if "-Q" not in r["period"] and r["base"] == newest})
    ann_growth = {y: round(100 * (lv[(y, "gdp")] / lv[(str(int(y) - 1), "gdp")] - 1), 1)
                  for y in annual if (str(int(y) - 1), "gdp") in lv}
    c = report["checks"]
    return {
        "quarters": quarters, "gdp_growth": [yoy(q, "gdp") for q in quarters],
        "mining_growth": [yoy(q, "mining") for q in quarters], "non_mining_growth": nm_growth,
        "annual_growth": ann_growth,
        "pipeline": {k: report[k] for k in ("releases_found", "releases_parsed", "first_quarter", "last_quarter", "observations")}
                    | {"bases": report["bases"], "not_parsed": len(report["not_parsed"])},
        "checks": {"quarters": {k: c["quarters_add_up_to_year"][k] for k in ("checked", "failures")},
                   "agreement": c["agreement_between_releases"]},
    }


def nowcast_data() -> dict | None:
    if not (SRC / "nowcast.json").exists():
        return None
    return json.loads((SRC / "nowcast.json").read_text())


def errata_data() -> dict | None:
    if not (SRC / "agency_errata.csv").exists():
        return None
    rows = list(csv.DictReader(open(SRC / "agency_errata.csv")))
    from collections import Counter
    return {"count": len(rows), "by_series": dict(Counter(r["series"] for r in rows)),
            "releases": len({(r["series"], r["first_release"]) for r in rows}),
            "rows": [{k: r[k] for k in ("series", "first_release", "releases", "table", "period", "what", "printed",
                                        "should_be", "evidence")} for r in rows]}


DOWNLOADS = ["cpi_all_vintages.csv", "trade_all_vintages.csv", "trade_exports_by_group.csv",
             "trade_exports_by_partner.csv", "gdp_quarterly.csv", "gdp_all_vintages.csv", "revisions_by_month.csv",
             "agency_errata.csv"]


def main() -> None:
    rows, checks = load()
    # One value per month and measure. Where a month was published on both index bases, the
    # December 2018 base (the current one) is used; inflation rates don't depend on the base.
    best: dict[tuple, dict] = {}
    for r in rows:
        key = (r["month"], r["measure"])
        if key not in best or r["base"] > best[key]["base"]:
            best[key] = r
    months = sorted({m for m, _ in best})
    series = {}
    for me in MEASURES:
        series[me] = {
            "inflation": [float(best[(m, me)]["inflation"]) if (m, me) in best and best[(m, me)]["inflation"] else None
                          for m in months],
            "index": [float(best[(m, me)]["index"]) if (m, me) in best and best[(m, me)]["base"] == "2018-12" else None
                      for m in months],
        }

    infl = series["all_items"]["inflation"]
    idx = series["all_items"]["index"]
    latest = len(months) - 1
    peak = max(range(len(months)), key=lambda i: infl[i] if infl[i] is not None else -1e9)
    low = min(range(len(months)), key=lambda i: infl[i] if infl[i] is not None else 1e9)
    # Largest one-month jump in the all-items index (Dec 2018 base only, so the base change isn't a jump).
    jumps = [(100 * (idx[i] / idx[i - 1] - 1), i) for i in range(1, len(months)) if idx[i] and idx[i - 1]]
    jump, jump_i = max(jumps)
    imp = series["imported_tradeables"]["inflation"]
    imp_peak = max((i for i in range(len(months)) if imp[i] is not None), key=lambda i: imp[i])

    groups, gfigs, scenario = group_data(months, idx)
    c = checks["checks"]
    data = {
        "months": months,
        "series": series,
        "figures": {
            "latest_month": months[latest], "latest_inflation": infl[latest],
            "year_ago_inflation": infl[latest - 12],
            "peak_month": months[peak], "peak_inflation": infl[peak],
            "low_month": months[low], "low_inflation": infl[low],
            "jump_month": months[jump_i], "jump_pct": round(jump, 1),
            "jump_from": idx[jump_i - 1], "jump_to": idx[jump_i],
            "imported_peak_month": months[imp_peak], "imported_peak": imp[imp_peak],
            "imported_latest": imp[latest], "non_tradeables_latest": series["non_tradeables"]["inflation"][latest],
            **gfigs,
        },
        "groups": groups,
        "scenario": scenario,
        "pipeline": {
            "releases_found": checks["releases_found"], "releases_parsed": checks["releases_parsed"],
            "not_parsed": checks["not_parsed"], "observations": checks["observations"],
            "first_month": checks["first_month"], "last_month": checks["last_month"],
        },
        "checks": {
            "arithmetic": {k: c["arithmetic"][k] for k in ("checked", "failures", "distinct_problems")},
            "agreement": {k: c["agreement_between_releases"][k] for k in ("values_published_more_than_once", "revised")}
                         | {"examples": c["agreement_between_releases"]["examples"][:5]},
            "excel_same_release": {k: c["pdf_vs_same_release_excel"][k] for k in ("workbooks", "compared", "mismatches", "mislinked")},
            "excel_series": {k: (c["series_vs_newest_excel"] or {}).get(k) for k in ("compared", "mismatches", "workbook")},
            "groups": c["groups_add_up_to_headline"],
            "contributions": {k: v for k, v in c["contributions_add_up_to_inflation"].items() if k != "examples"},
        },
    }
    data["caught"] = caught(checks)
    data["trade"] = trade_data()
    if data["trade"]:
        data["trade"]["real"] = real_trade(data["trade"])
    data["products"] = products()
    data["revisions"] = revisions()
    data["gdp"] = gdp_data()
    data["nowcast"] = nowcast_data()
    data["errata"] = errata_data()
    data["downloads"] = []
    for name in DOWNLOADS:
        if (SRC / name).exists():
            shutil.copyfile(SRC / name, OUT.with_name(name))
            data["downloads"].append({"file": name, "kb": round((SRC / name).stat().st_size / 1024)})
    OUT.write_text(json.dumps(data, separators=(",", ":")))
    shutil.copyfile(SRC / "cpi_monthly.csv", OUT.with_name("cpi_monthly.csv"))  # the page's download links
    if data["trade"]:
        shutil.copyfile(SRC / "trade_monthly.csv", OUT.with_name("trade_monthly.csv"))
        print(json.dumps(data["trade"]["figures"], indent=2))
        print(json.dumps(data["trade"]["checks"], indent=2))
        print("\n".join(data["trade"]["caught"]))
    try:
        card_image(data, OUT.parent.parent / "assets" / "open-stats.png")
    except ImportError:
        print("matplotlib not installed: card image not redrawn")
    print(f"wrote {OUT} ({len(months)} months, {months[0]} to {months[-1]})")
    print(json.dumps(data["figures"], indent=2))
    print(json.dumps(data["checks"], indent=2)[:3000])


def card_image(data: dict, path: Path) -> None:
    """The portfolio card's picture, in the same style as the other cards (1176 x 661): inflation since 2012 on the
    left, and exports by year split into diamonds, copper and everything else on the right."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    navy, blue, copper, light, muted, grid = "#0b2341", "#0063a6", "#b8692e", "#c9d1db", "#667180", "#e6eaef"
    p = data.get("products")
    fig, axes = plt.subplots(1, 2 if p else 1, figsize=(11.76, 6.61), dpi=100,
                             gridspec_kw={"width_ratios": [1.15, 1]} if p else None)
    axes = list(axes) if p else [axes]
    fig.subplots_adjust(left=0.065, right=0.985, top=0.88, bottom=0.08, wspace=0.18)

    def style(ax, title):
        ax.set_title(title, loc="left", fontsize=19, fontweight="bold", color=navy, pad=14)
        ax.grid(axis="y", color=grid, linewidth=1.2)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#8b96a5")
        ax.tick_params(colors=muted, labelsize=15, length=0, pad=8)

    ax = axes[0]
    months, v = data["months"], data["series"]["all_items"]["inflation"]
    xs = range(len(months))
    ax.fill_between(xs, v, 0, color=navy, alpha=0.06, linewidth=0)
    ax.plot(xs, v, color=navy, linewidth=3, solid_joinstyle="round")
    ax.plot([len(v) - 1], [v[-1]], "o", color=blue, markersize=12, markeredgecolor="white", markeredgewidth=2.5, zorder=5)
    ax.annotate(f"{v[-1]:.1f}%", (len(v) - 1, v[-1]), xytext=(-12, 12), textcoords="offset points", ha="right",
                fontsize=16, fontweight="bold", color=muted)
    ticks = [k for k, m in enumerate(months) if m.endswith("-01") and int(m[:4]) % 4 == 0]
    ax.set_xticks(ticks, [months[k][:4] for k in ticks])
    ax.set_ylim(min(0, min(v)) - 0.5, max(v) * 1.15)
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.0f}%")
    ax.set_xlim(-1, len(v))
    style(ax, "Inflation")

    if p:
        ax = axes[1]
        ys, full = p["years"], [m == 12 for m in p["months_in_year"]]
        d = [x / 1000 for x in p["groups"]["diamonds"]]
        c = [x / 1000 for x in p["groups"]["copper"]]
        r = [(t - a - b) / 1000 for t, a, b in zip(p["total"], p["groups"]["diamonds"], p["groups"]["copper"])]
        for k in range(len(ys)):
            a = 1 if full[k] else 0.45
            ax.bar(k, d[k], color=navy, alpha=a, width=0.72)
            ax.bar(k, c[k], bottom=d[k], color=copper, alpha=a, width=0.72)
            ax.bar(k, r[k], bottom=d[k] + c[k], color=light, alpha=a, width=0.72)
        ticks = [k for k, y in enumerate(ys) if int(y) % 4 == 0]
        ax.set_xticks(ticks, [ys[k] for k in ticks])
        ax.yaxis.set_major_formatter(lambda y, _: f"P{y:.0f}bn")
        style(ax, "Exports: diamonds, copper")
    fig.savefig(path)
    plt.close(fig)

if __name__ == "__main__":
    main()
