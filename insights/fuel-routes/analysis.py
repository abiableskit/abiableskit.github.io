"""Did moving Botswana's fuel off the South African route make imports cheaper to bring in?

Two tests:
1. Landed cost per tonne of fuel by origin (UN Comtrade, Botswana's own CIF records).
2. Freight as a share of the import bill, before and after Botswana Oil's import mandate
   (1 April 2024), allowing for the oil price and a time trend (Statistics Botswana monthly digests).
"""
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
STATS = HERE.parent.parent / "botswana-open-stats"
ORIGINS = ["710", "516", "508", "716"]


def load_fuel():
    return json.loads((HERE / "data" / "fuel_by_origin.json").read_text())


def origin_table(d):
    """Tonnes, share of tonnes and landed US$ per tonne by origin and year (bad weights excluded)."""
    out = {}
    for year, rows in d["years"].items():
        if year in d.get("known_errors", {}):
            continue
        known = {p: v for p, v in rows.items() if p != "0" and v[1] and v[1] >= 1000_000}
        world = rows.get("0", [None, None])[1]
        total_t = (world if world else sum(v[1] for v in known.values())) / 1000
        out[year] = {
            p: {
                "tonnes": round(v[1] / 1000),
                "share_pct": round(100 * v[1] / 1000 / total_t, 2),
                "usd_per_t": round(v[0] / (v[1] / 1000)),
            }
            for p, v in known.items()
        }
        out[year]["total_tonnes"] = round(total_t)
    return out


def namibia_vs_sa(table):
    """Namibian landed price relative to South African, per year, and pooled by volume."""
    per_year, nam_v, nam_t, sa_v, sa_t = {}, 0, 0, 0, 0
    for y, r in table.items():
        if "516" in r and "710" in r:
            per_year[y] = round(100 * (r["516"]["usd_per_t"] / r["710"]["usd_per_t"] - 1), 1)
            nam_v += r["516"]["usd_per_t"] * r["516"]["tonnes"]; nam_t += r["516"]["tonnes"]
            sa_v += r["710"]["usd_per_t"] * r["710"]["tonnes"]; sa_t += r["710"]["tonnes"]
    pooled = round(100 * ((nam_v / nam_t) / (sa_v / sa_t) - 1), 1)
    return per_year, pooled


def saving_2024(table):
    """What the 2024 Namibian and Mozambican tonnes would have cost at South Africa's landed price."""
    r = table["2024"]
    sa = r["710"]["usd_per_t"]
    return round(sum(r[p]["tonnes"] * (sa - r[p]["usd_per_t"]) for p in ("516", "508")) / 1e6, 1)


def monthly_freight():
    """Latest published value of freight and imports (CIF, as on the corridor page) per month, with the Brent price."""
    latest = {}
    with open(STATS / "trade_monthly.csv") as f:
        for x in csv.DictReader(f):
            k = (x["month"], x["measure"])
            if k not in latest or x["release"] > latest[k][0]:
                latest[k] = (x["release"], float(x["value"]))
    brent = {}
    with open(STATS / "external" / "MCOILBRENTEU.csv") as f:
        for x in csv.DictReader(f):
            brent[x["observation_date"][:7]] = float(x["MCOILBRENTEU"])
    rows = []
    for m in sorted({m for m, _ in latest}):
        fr, fob = latest.get((m, "freight")), latest.get((m, "imports_cif"))
        if fr and fob and m in brent:
            rows.append({"month": m, "freight": fr[1], "fob": fob[1], "share": 100 * fr[1] / fob[1], "brent": brent[m]})
    return rows


def year_shares(rows):
    """Freight share by April-to-March year, so each year lines up with the mandate date."""
    out = []
    for start in range(2012, 2027):
        a, b = f"{start}-04", f"{start + 1}-03"
        s = [r for r in rows if a <= r["month"] <= b]
        if len(s) >= 6:
            out.append({"year": f"{start}/{str(start + 1)[2:]}", "months": len(s),
                        "share_pct": round(100 * sum(r["freight"] for r in s) / sum(r["fob"] for r in s), 2)})
    return out


def step_at(rows, date):
    """Size of a step in the freight share from `date`, after last month's Brent and a trend."""
    y, X = [], []
    for i in range(1, len(rows)):
        y.append(rows[i]["share"])
        X.append([1.0, rows[i - 1]["brent"], i / 12, 1.0 if rows[i]["month"] >= date else 0.0])
    return round(float(np.linalg.lstsq(np.array(X), np.array(y), rcond=None)[0][3]), 2)


def placebo(rows):
    """The same step tested at other Aprils: if earlier dates give similar steps, the rise predates the mandate."""
    return {d: step_at(rows, d) for d in ("2021-04", "2022-04", "2023-04", "2024-04", "2025-04")}


def mandate_effect(rows, seed=1, reps=2000, block=12):
    """Monthly freight share on last month's Brent, a time trend and an after-April-2024 step.
    95% range from a moving-block bootstrap (12-month blocks keep the seasonality and persistence)."""
    y, X = [], []
    for i in range(1, len(rows)):
        y.append(rows[i]["share"])
        X.append([1.0, rows[i - 1]["brent"], i / 12, 1.0 if rows[i]["month"] >= "2024-04" else 0.0])
    X, y = np.array(X), np.array(y)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    rng, n, draws = np.random.default_rng(seed), len(y), []
    for _ in range(reps):
        idx = []
        while len(idx) < n:
            s = rng.integers(0, n - block)
            idx.extend(range(s, s + block))
        idx = np.array(idx[:n])
        draws.append(np.linalg.lstsq(X[idx], y[idx], rcond=None)[0][3])
    lo, hi = np.percentile(draws, [2.5, 97.5])
    fob_2025 = sum(r["fob"] for r in rows if r["month"].startswith("2025"))
    return {
        "step_points": round(float(beta[3]), 2), "ci": [round(float(lo), 2), round(float(hi), 2)],
        "brent_per_10usd": round(float(beta[1]) * 10, 3), "months": n,
        "first": rows[1]["month"], "last": rows[-1]["month"],
        "pula_m_per_year_2025": round(float(beta[3]) / 100 * fob_2025),
    }


def break_test(rows, date, seasonal=False, seed=1, reps=2000, block=12):
    """Exploratory structural-break test: monthly freight share on last month's Brent, a linear trend, a step from
    `date` and (optionally) calendar-month dummies. 95% range and two-sided p from a moving-block bootstrap
    (12-month blocks), which keeps the serial correlation and seasonality of the residuals."""
    y, X = [], []
    for i in range(1, len(rows)):
        m = rows[i]["month"]
        x = [1.0, rows[i - 1]["brent"], i / 12, 1.0 if m >= date else 0.0]
        if seasonal:
            x += [1.0 if int(m[5:]) == k else 0.0 for k in range(2, 13)]
        y.append(rows[i]["share"])
        X.append(x)
    X, y = np.array(X), np.array(y)
    step = float(np.linalg.lstsq(X, y, rcond=None)[0][3])
    rng, n, draws = np.random.default_rng(seed), len(y), []
    for _ in range(reps):
        idx = []
        while len(idx) < n:
            s0 = rng.integers(0, n - block)
            idx.extend(range(s0, s0 + block))
        idx = np.array(idx[:n])
        draws.append(np.linalg.lstsq(X[idx], y[idx], rcond=None)[0][3])
    draws = np.array(draws)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = min(1.0, 2 * min((draws <= 0).mean(), (draws >= 0).mean()))
    return {"date": date, "seasonal": seasonal, "step": round(step, 3), "ci": [round(float(lo), 3), round(float(hi), 3)],
            "p": round(float(p), 3)}


def build():
    d = load_fuel()
    t = origin_table(d)
    per_year, pooled = namibia_vs_sa(t)
    rows = monthly_freight()
    return {
        "origins": t, "namibia_vs_sa_pct": per_year, "namibia_vs_sa_pooled_pct": pooled,
        "saving_2024_usd_m": saving_2024(t), "freight_years": year_shares(rows),
        "mandate": mandate_effect(rows), "placebo": placebo(rows), "policy": d["policy"],
        "breaks": [break_test(rows, dt, sz) for dt in ("2022-04", "2024-04") for sz in (False, True)],
    }


if __name__ == "__main__":
    print(json.dumps(build(), indent=1))
