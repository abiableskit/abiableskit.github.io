"""Phase two: why did Botswana's unemployment rise, and what does that imply for policy?

Four tests, each on World Bank / ILO data stored in data/phase2_snapshot.json (standard library only):

  1. Peers. Where Botswana stands against seven Southern African countries, and why the lowest rates are not the best
     labour markets (where few people have wage jobs, open unemployment is low because people cannot afford it).
  2. Decomposition. Unemployment u = 1 - E/L, where E/P is the share of adults employed and L/P the share in the labour
     force. Holding participation at its 2019 level shows how much of the rise came from fewer jobs per adult and how much
     from more people looking for work.
  3. Growth and jobs (Okun's law). Does unemployment fall in years when the economy grows? Botswana alone (20 years) and an
     eight-country panel with country effects, with bootstrap intervals, because 20 points can mislead.
  4. Structure. What share of output and of jobs each sector has, manufacturing against peers, and unemployment by
     education level.

Everything here describes associations in modelled estimates. None of it proves what caused unemployment to rise.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).parent
SNAP = HERE / "data" / "phase2_snapshot.json"


def _ols(x: list[float], y: list[float]) -> tuple[float, float]:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((a - mx) ** 2 for a in x)
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    return slope, my - slope * mx


def _r2(x, y, slope, icept):
    my = sum(y) / len(y)
    ss_tot = sum((b - my) ** 2 for b in y)
    ss_res = sum((b - (icept + slope * a)) ** 2 for a, b in zip(x, y))
    return 1 - ss_res / ss_tot


def _pct(vals, q):
    v = sorted(vals)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def okun(snap: dict) -> dict:
    years = snap["years"]
    U, G = snap["peers"]["SL.UEM.TOTL.ZS"], snap["peers"]["NY.GDP.MKTP.KD.ZG"]
    rng = random.Random(11)

    def pairs(iso, skip_2020=False):
        out = []
        for i in range(1, len(years)):
            if skip_2020 and years[i] in (2020, 2021):
                continue
            out.append((G[iso][i], U[iso][i] - U[iso][i - 1]))
        return out

    bw = pairs("BWA")
    x, y = [p[0] for p in bw], [p[1] for p in bw]
    slope, icept = _ols(x, y)
    boots = []
    for _ in range(4000):
        s = [bw[rng.randrange(len(bw))] for _ in bw]
        xs = [p[0] for p in s]
        if max(xs) - min(xs) < 1e-9:
            continue
        boots.append(_ols(xs, [p[1] for p in s])[0])
    bw_nocovid = pairs("BWA", skip_2020=True)
    slope_nc, _ = _ols([p[0] for p in bw_nocovid], [p[1] for p in bw_nocovid])

    # Panel with country effects: demean growth and change in unemployment within each country, then one slope.
    def panel_slope(isos):
        xs, ys = [], []
        for iso in isos:
            p = pairs(iso)
            mx, my = sum(a for a, _ in p) / len(p), sum(b for _, b in p) / len(p)
            xs += [a - mx for a, _ in p]
            ys += [b - my for _, b in p]
        return sum(a * b for a, b in zip(xs, ys)) / sum(a * a for a in xs)

    isos = list(snap["countries"])
    panel = panel_slope(isos)
    pboots = [panel_slope([rng.choice(isos) for _ in isos]) for _ in range(2000)]
    return {
        "botswana": {"slope": round(slope, 3), "intercept": round(icept, 2), "r2": round(_r2(x, y, slope, icept), 2),
                     "ci": [round(_pct(boots, .025), 3), round(_pct(boots, .975), 3)], "n": len(bw),
                     "slope_without_2020_2021": round(slope_nc, 3),
                     "points": [{"year": years[i], "growth": G["BWA"][i], "change": round(U["BWA"][i] - U["BWA"][i - 1], 1)}
                                for i in range(1, len(years))]},
        "panel": {"slope": round(panel, 3), "ci": [round(_pct(pboots, .025), 3), round(_pct(pboots, .975), 3)],
                  "countries": len(isos), "n": len(isos) * (len(years) - 1)},
    }


def decompose(snap: dict, base: int = 2019, last: int = 2025) -> dict:
    yrs, bw = snap["years"], snap["botswana"]
    i0, i1 = yrs.index(base), yrs.index(last)
    lf, ep = bw["SL.TLF.CACT.ZS"]["values"], bw["SL.EMP.TOTL.SP.ZS"]["values"]
    u = lambda e, l: 100 * (1 - e / l)
    total = {"base": round(u(ep[i0], lf[i0]), 1), "last": round(u(ep[i1], lf[i1]), 1),
             "if_participation_unchanged": round(u(ep[i1], lf[i0]), 1),
             "participation": [lf[i0], lf[i1]], "employment_ratio": [ep[i0], ep[i1]]}
    total["from_jobs"] = round(total["if_participation_unchanged"] - total["base"], 1)
    total["from_participation"] = round(total["last"] - total["if_participation_unchanged"], 1)
    ylf = bw["SL.TLF.ACTI.1524.ZS"]["values"]
    yu = snap["peers"]["SL.UEM.1524.ZS"]["BWA"]
    yep = [l * (1 - r / 100) for l, r in zip(ylf, yu)]
    youth = {"base": yu[i0], "last": yu[i1], "participation": [ylf[i0], ylf[i1]],
             "employment_ratio": [round(yep[i0], 1), round(yep[i1], 1)],
             "if_participation_unchanged": round(u(yep[i1], ylf[i0]), 1)}
    youth["from_jobs"] = round(youth["if_participation_unchanged"] - youth["base"], 1)
    youth["from_participation"] = round(youth["last"] - youth["if_participation_unchanged"], 1)
    return {"base": base, "last": last, "total": total, "youth": youth,
            "series": {"participation": lf, "employment_ratio": ep, "youth_participation": ylf,
                       "youth_employment_ratio": [round(v, 1) for v in yep]}}


def structure(snap: dict) -> dict:
    yrs, bw = snap["years"], snap["botswana"]
    last = len(yrs) - 1
    v = lambda c, i=last: bw[c]["values"][i]
    sectors = [
        {"sector": "Agriculture", "gdp": v("NV.AGR.TOTL.ZS"), "jobs": v("SL.AGR.EMPL.ZS")},
        {"sector": "Industry (mining, manufacturing, construction, utilities)", "gdp": v("NV.IND.TOTL.ZS"), "jobs": v("SL.IND.EMPL.ZS")},
        {"sector": "Services", "gdp": v("NV.SRV.TOTL.ZS"), "jobs": v("SL.SRV.EMPL.ZS")},
    ]
    for s in sectors:
        s["jobs_per_point_of_gdp"] = round(s["jobs"] / s["gdp"], 2)
    edu = {k: {"2019": bw[c]["values"][yrs.index(2019)], "2024": bw[c]["values"][yrs.index(2024)]}
           for k, c in (("Advanced (tertiary)", "SL.UEM.ADVN.ZS"), ("Intermediate (secondary)", "SL.UEM.INTM.ZS"), ("Basic", "SL.UEM.BASC.ZS"))}
    return {"year": yrs[last], "sectors": sectors,
            "industry_gdp_2005": bw["NV.IND.TOTL.ZS"]["values"][0], "manufacturing_gdp_2005_peak": max(bw["NV.IND.MANF.ZS"]["values"]),
            "manufacturing_gdp": v("NV.IND.MANF.ZS"), "manufacturing_peers": snap["peers_latest"]["NV.IND.MANF.ZS"],
            "education": edu, "neet_2024": bw["SL.UEM.NEET.ZS"]["values"][yrs.index(2024)],
            "neet_2019": bw["SL.UEM.NEET.ZS"]["values"][yrs.index(2019)]}


def peers(snap: dict) -> dict:
    yrs, names = snap["years"], snap["countries"]
    U, Y = snap["peers"]["SL.UEM.TOTL.ZS"], snap["peers"]["SL.UEM.1524.ZS"]
    W = snap["peers_latest"]["SL.EMP.WORK.ZS"]
    i19, il = yrs.index(2019), len(yrs) - 1
    rows = [{"iso": k, "country": n, "total": U[k][il], "youth": Y[k][il], "total_change": round(U[k][il] - U[k][i19], 1),
             "youth_change": round(Y[k][il] - Y[k][i19], 1), "wage_share": W[k]} for k, n in names.items()]
    rows.sort(key=lambda r: -r["youth"])
    rank = [r["iso"] for r in rows].index("BWA") + 1
    # Rank correlation between the share of workers with wage jobs and the unemployment rate.
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos + 1
        return r
    a, b = ranks([r["wage_share"] for r in rows]), ranks([r["total"] for r in rows])
    n = len(rows)
    rho = 1 - 6 * sum((x - y) ** 2 for x, y in zip(a, b)) / (n * (n * n - 1))
    return {"year": yrs[il], "rows": rows, "botswana_youth_rank": rank, "n": n, "wage_share_rank_corr": round(rho, 2),
            "series": {"years": yrs, "total": U, "youth": Y}}


# Statistics Botswana, Botswana Multi-Topic Household Survey 2024/25, Labour Force Preliminary Stats Brief (March 2026),
# Table 1. Counts as published; an independent check on the ILO-based decomposition.
BMTHS_URL = "https://statsbots.org.bw/sites/default/files/Botswana%20Multitopic%20Household%20Survey%20Stats%20Brief%202025.pdf"
BMTHS = {
    "2015/16": {"pop15": 1_349_008, "outside": 512_274, "labour_force": 836_734, "employed": 689_528, "unemployed": 147_206,
                "youth_pop": 747_635, "youth_labour_force": 427_089, "youth_rate": 25.1, "rate": 17.6},
    "2024/25": {"pop15": 1_566_657, "outside": 548_558, "labour_force": 1_018_099, "employed": 804_663, "unemployed": 213_437,
                "youth_pop": 739_760, "youth_labour_force": 467_267, "youth_rate": 28.9, "rate": 21.0},
}


def official_check() -> dict:
    """The same split on Statistics Botswana's own survey counts (ages 15+; youth here is 15-35, Botswana's definition)."""
    a, b = BMTHS["2015/16"], BMTHS["2024/25"]
    r = lambda x, y: 100 * x / y
    lf0, lf1 = r(a["labour_force"], a["pop15"]), r(b["labour_force"], b["pop15"])
    ep0, ep1 = r(a["employed"], a["pop15"]), r(b["employed"], b["pop15"])
    u0, u1 = r(a["unemployed"], a["labour_force"]), r(b["unemployed"], b["labour_force"])
    cf = 100 * (1 - ep1 / lf0)
    ylf0, ylf1 = r(a["youth_labour_force"], a["youth_pop"]), r(b["youth_labour_force"], b["youth_pop"])
    yem0 = a["youth_labour_force"] * (1 - a["youth_rate"] / 100)
    yem1 = b["youth_labour_force"] * (1 - b["youth_rate"] / 100)
    yep0, yep1 = r(yem0, a["youth_pop"]), r(yem1, b["youth_pop"])
    ycf = 100 * (1 - yep1 / ylf0)
    rd = lambda v: round(v, 1)
    return {"source": BMTHS_URL, "years": ["2015/16", "2024/25"], "counts": BMTHS,
            "total": {"participation": [rd(lf0), rd(lf1)], "employment_ratio": [rd(ep0), rd(ep1)], "rate": [rd(u0), rd(u1)],
                      "if_participation_unchanged": rd(cf), "from_participation": rd(u1 - cf), "from_jobs": rd(cf - u0),
                      "labour_force_growth_pct": rd(100 * (b["labour_force"] / a["labour_force"] - 1)),
                      "employment_growth_pct": rd(100 * (b["employed"] / a["employed"] - 1))},
            "youth": {"population_growth_pct": rd(100 * (b["youth_pop"] / a["youth_pop"] - 1)),
                      "labour_force_growth_pct": rd(100 * (b["youth_labour_force"] / a["youth_labour_force"] - 1)),
                      "participation": [rd(ylf0), rd(ylf1)], "employment_ratio": [rd(yep0), rd(yep1)],
                      "rate": [a["youth_rate"], b["youth_rate"]], "if_participation_unchanged": rd(ycf),
                      "employed_growth_pct": rd(100 * (yem1 / yem0 - 1))}}


def build() -> dict:
    snap = json.loads(SNAP.read_text())
    return {"source": snap["source"], "countries": snap["countries"], "peers": peers(snap), "decomposition": decompose(snap),
            "okun": okun(snap), "structure": structure(snap), "official_check": official_check()}


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in build().items() if k != "peers"}, indent=1)[:4000])
