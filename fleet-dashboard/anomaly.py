"""Anomaly detection: would a machine-learning detector, with no rules written by hand, find the same problems?

Each truck-month is described relative to the other trucks on its route that month (fuel use, share of days worked,
share of km empty, share of deliveries on time), so a long-haul truck is only compared with long-haul trucks. An
Isolation Forest (scikit-learn) then scores how unusual each truck-month is: it repeatedly splits the data at random
and measures how few splits it takes to isolate a point. Odd points are isolated quickly.

Because the data is simulated, the truly abnormal truck-months are known (T07 from July, T15 all year), so the detector
can be scored honestly. It is unsupervised: those labels are used only to score it, never to train it.
"""
from __future__ import annotations

from statistics import median

import numpy as np
from sklearn.ensemble import IsolationForest

FEATURES = ["Fuel use vs route", "Days worked vs route", "Empty km vs route", "On time vs route"]


def _ratios(r):
    return (100 * r["litres"] / r["km"] if r["km"] else 0.0, r["days_worked"] / r["days_available"],
            r["empty_km"] / r["km"] if r["km"] else 0.0, r["on_time"] / r["deliveries"] if r["deliveries"] else 1.0)


def detect(rows: list[dict], trucks: list[str]) -> dict:
    groups = {}
    for r in rows:
        groups.setdefault((r["month"], r["route"]), []).append(r)
    med = {k: [median(_ratios(r)[i] for r in g) for i in range(4)] for k, g in groups.items()}
    X, keys = [], []
    for r in rows:
        m, v = med[(r["month"], r["route"])], _ratios(r)
        # fuel and days as ratios to the route median; empty and on-time as differences in points
        X.append([v[0] / m[0] - 1, v[1] / m[1] - 1, 100 * (v[2] - m[2]), 100 * (v[3] - m[3])])
        keys.append(r)
    X = np.array(X)
    scale = np.median(np.abs(X - np.median(X, axis=0)), axis=0) * 1.4826   # robust spread, so no feature dominates
    Z = (X - np.median(X, axis=0)) / np.where(scale > 0, scale, 1)
    forest = IsolationForest(n_estimators=500, random_state=0).fit(Z)
    score = -forest.score_samples(Z)  # higher = more unusual
    truth = [1 if (r["truck"] == "T07" and int(r["month"][5:]) >= 7) or r["truck"] == "T15" else 0 for r in keys]
    months = sorted({r["month"] for r in rows})
    out = []
    for r, s, z, t in zip(keys, score, Z, truth):
        out.append([months.index(r["month"]), trucks.index(r["truck"]), round(float(s), 4), int(np.argmax(np.abs(z))), t])
    out.sort(key=lambda x: -x[2])
    n_true = sum(truth)

    def at(top_pct):
        k = round(len(out) * top_pct / 100)
        hit = sum(x[4] for x in out[:k])
        return {"flagged": k, "correct": hit, "precision": round(100 * hit / k, 1) if k else None,
                "recall": round(100 * hit / n_true, 1)}

    # Average precision: one number for how well the ranking puts the real problems first (1 = perfect).
    hits, ap = 0, 0.0
    for i, x in enumerate(out, 1):
        if x[4]:
            hits += 1
            ap += hits / i
    # Averaged over the year per truck: one odd month is noise, a truck that is odd month after month is a problem.
    per_truck = {}
    for x in out:
        per_truck.setdefault(trucks[x[1]], []).append(x[2])
    ranking = sorted(({"truck": t, "mean_score": round(sum(v) / len(v), 4)} for t, v in per_truck.items()),
                     key=lambda d: -d["mean_score"])
    return {
        "truck_ranking": ranking,
        "method": "Isolation Forest (scikit-learn, 500 trees) on truck-months compared with their route that month; unsupervised.",
        "features": FEATURES, "row_fields": ["month", "truck", "score", "top_feature", "designed_problem"], "rows": out,
        "n_designed": n_true, "average_precision": round(ap / n_true, 3), "base_rate_pct": round(100 * n_true / len(out), 1),
        "at_5pct": at(5), "at_10pct": at(10),
    }
