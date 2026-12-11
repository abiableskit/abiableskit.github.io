"""Forecasting Botswana's monthly freight bill on imports: do machine-learning models beat simple rules?

Same discipline as the CPI forecast in Botswana Open Stats:
  * Every forecast uses only months published by then (expanding window), refit each month.
  * Horizons 1, 3 and 6 months ahead.
  * The method for each horizon is chosen on forecasts made for 2017-2021, then scored once on 2022 onward.
  * Baselines: same month last year (seasonal naive), and the average of the last 12 months.
  * Machine learning: ridge regression and gradient boosting on lags of freight and of import value (FOB), plus month of year.
  * The gain over the best baseline gets a 95% interval from a moving-block bootstrap (blocks of 12 months), because
    errors in neighbouring months are related.
Freight is in pula millions, from Statistics Botswana's monthly trade digests (latest revision of each month).
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZONS = (1, 3, 6)
SELECT = ("2017-01", "2021-12")
TEST_FROM = "2022-01"
LAGS = (0, 1, 2, 11)   # relative to the forecast origin: last month, the two before, and a year before the origin


def _features(fr, fob, t, h):
    """Features known at origin t to forecast month t+h."""
    target_month = (t + h) % 12
    row = [fr[t - l] for l in LAGS] + [fob[t - l] for l in (0, 1, 11)]
    row += [fr[t + h - 12] if t + h - 12 <= t else fr[t - 12]]          # same month a year before the target
    row += [np.mean(fr[t - 11:t + 1])]
    row += [1.0 if target_month == m else 0.0 for m in range(12)]
    return row


def _methods():
    return {
        "Same month last year": None,
        "Average of last 12 months": None,
        "Ridge regression": lambda: make_pipeline(StandardScaler(), Ridge(alpha=3.0)),
        "Gradient boosting": lambda: HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=300, random_state=0),
    }


def _block_ci(diff, block=12, n=2000, seed=1):
    rng = np.random.default_rng(seed)
    d = np.asarray(diff)
    starts = np.arange(len(d) - block + 1)
    means = []
    for _ in range(n):
        idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, int(np.ceil(len(d) / block)))])[:len(d)]
        means.append(d[idx].mean())
    return [round(float(np.percentile(means, 2.5)), 1), round(float(np.percentile(means, 97.5)), 1)]


def run(months: list[str], freight: list[float], fob: list[float]) -> dict:
    fr, fb = np.array(freight), np.array(fob)
    n = len(months)
    first_origin = 24
    forecasts = {h: {m: [] for m in _methods()} for h in HORIZONS}   # (target index, prediction)
    for h in HORIZONS:
        for t in range(first_origin, n - h):
            if months[t + h] < SELECT[0]:
                continue
            for name, make in _methods().items():
                if name == "Same month last year":
                    p = fr[t + h - 12] if t + h - 12 <= t else fr[t + h - 24]
                elif name == "Average of last 12 months":
                    p = fr[t - 11:t + 1].mean()
                else:
                    X = np.array([_features(fr, fb, s, h) for s in range(12, t - h + 1)])
                    y = np.array([fr[s + h] for s in range(12, t - h + 1)])
                    p = float(make().fit(X, y).predict(np.array([_features(fr, fb, t, h)]))[0])
                forecasts[h][name].append((t + h, float(p)))

    out = {"horizons": {}}
    for h in HORIZONS:
        res = {}
        for name, fc in forecasts[h].items():
            sel = [abs(p - fr[i]) for i, p in fc if SELECT[0] <= months[i] <= SELECT[1]]
            tst = [(i, p - fr[i]) for i, p in fc if months[i] >= TEST_FROM]
            res[name] = {"selection_mae": round(float(np.mean(sel)), 1), "test_mae": round(float(np.mean([abs(e) for _, e in tst])), 1),
                         "n_test": len(tst)}
        chosen = min(res, key=lambda k: res[k]["selection_mae"])
        baselines = ["Same month last year", "Average of last 12 months"]
        best_base = min(baselines, key=lambda k: res[k]["selection_mae"])
        err = lambda name: {i: abs(p - fr[i]) for i, p in forecasts[h][name] if months[i] >= TEST_FROM}
        ec, eb = err(chosen), err(best_base)
        diff = [eb[i] - ec[i] for i in sorted(ec)]
        out["horizons"][str(h)] = {"methods": res, "chosen": chosen, "best_baseline": best_base,
                                   "gain_vs_baseline": round(float(np.mean(diff)), 1) if chosen != best_base else 0.0,
                                   "gain_ci": _block_ci(diff) if chosen != best_base else [0.0, 0.0],
                                   "band80": round(float(np.percentile([abs(fr[i] - p) for i, p in forecasts[h][chosen]
                                                                        if months[i] >= TEST_FROM], 80)), 1)}

    # Path for the next six months from the last published month, each horizon's chosen method, refit on everything.
    t = n - 1
    path = []
    for h in range(1, 7):
        hh = min(HORIZONS, key=lambda x: abs(x - h)) if h not in HORIZONS else h
        name = out["horizons"][str(hh)]["chosen"]
        if name == "Same month last year":
            p = float(fr[t + h - 12])
        elif name == "Average of last 12 months":
            p = float(fr[t - 11:t + 1].mean())
        else:
            make = _methods()[name]
            X = np.array([_features(fr, fb, s, h) for s in range(12, t - h + 1)])
            y = np.array([fr[s + h] for s in range(12, t - h + 1)])
            p = float(make().fit(X, y).predict(np.array([_features(fr, fb, t, h)]))[0])
        y_, m_ = int(months[t][:4]), int(months[t][5:]) + h
        y_, m_ = y_ + (m_ - 1) // 12, (m_ - 1) % 12 + 1
        band = out["horizons"][str(hh)]["band80"]
        path.append({"month": f"{y_}-{m_:02d}", "forecast": round(p, 1), "lo": round(p - band, 1), "hi": round(p + band, 1), "method": name})
    out["path"] = path
    out["average_line"] = round(float(fr[t - 11:t + 1].mean()), 1)
    out["recent"] = [{"month": months[i], "freight": round(float(fr[i]), 1)} for i in range(n - 36, n)]
    out["select_years"] = f"{SELECT[0][:4]}-{SELECT[1][:4]}"
    out["test_from"] = TEST_FROM
    out["last_month"] = months[-1]
    return out
