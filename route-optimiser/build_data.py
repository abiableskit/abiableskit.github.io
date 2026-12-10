"""Route optimiser: which depot should supply which town, and with how many trucks?

A fictional distributor runs two depots, Gaborone and Francistown, and delivers to ten towns every week. Each truck
carries up to 30 tonnes and every trip is a round trip from its depot. The question is the one every distributor asks:
given depot capacity, which depot should serve which town, at the lowest cost?

This is a small mixed-integer linear programme (trucks must be whole numbers), solved with SciPy's HiGHS solver. It is
compared with the rule of thumb most firms use: serve every town from its nearest depot, and send any overflow from
the other depot. The page then shows what happens to cost as Francistown's capacity changes, so a manager can see what
extra depot space is worth.

Demand is simulated and distances are estimates (straight-line distance between approximate town coordinates, times
1.25 for roads). Nothing here describes a real company.

Run:  python build_data.py     (needs scipy; writes data.json)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

HERE = Path(__file__).parent

TRUCK_TONNES = 30
PULA_PER_KM = 11.00       # running cost per truck-km, the same assumption as the fleet dashboard (about P11 per km)
ROAD_FACTOR = 1.25        # roads are longer than straight lines
LOCAL_KM = 15             # a delivery inside the depot's own town still costs a short round trip

# Approximate coordinates (latitude, longitude). Demand in tonnes a week is simulated.
TOWNS = {
    "Gaborone": (-24.654, 25.908, 220), "Molepolole": (-24.406, 25.495, 90), "Lobatse": (-25.224, 25.674, 70),
    "Mahalapye": (-23.105, 26.814, 80), "Palapye": (-22.546, 27.125, 85), "Serowe": (-22.387, 26.711, 75),
    "Francistown": (-21.170, 27.508, 160), "Maun": (-19.983, 23.425, 110), "Kasane": (-17.798, 25.152, 60),
    "Ghanzi": (-21.697, 21.646, 50),
}
DEPOTS = {"Gaborone": 900, "Francistown": 400}   # weekly capacity in tonnes (Francistown is varied below)


def km(a: str, b: str) -> float:
    (la1, lo1, _), (la2, lo2, _) = TOWNS[a], TOWNS[b]
    if a == b:
        return LOCAL_KM / 2
    p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return round(6371 * math.acos(min(1.0, c)) * ROAD_FACTOR, 1)


def trip_cost(depot: str, town: str) -> float:
    return 2 * km(depot, town) * PULA_PER_KM


def solve(capacity: dict[str, float]) -> dict:
    """Minimise truck cost. Variables: tonnes x[d,t] (continuous) and trucks n[d,t] (integer), x <= 30 n."""
    depots, towns = list(capacity), list(TOWNS)
    pairs = [(d, t) for d in depots for t in towns]
    P = len(pairs)
    c = np.concatenate([np.zeros(P), [trip_cost(d, t) for d, t in pairs]])
    integrality = np.concatenate([np.zeros(P), np.ones(P)])
    rows, lo, hi = [], [], []
    for t in towns:  # every town gets exactly its demand
        rows.append([1.0 if p[1] == t else 0.0 for p in pairs] + [0.0] * P); lo.append(TOWNS[t][2]); hi.append(TOWNS[t][2])
    for d in depots:  # no depot ships more than its capacity
        rows.append([1.0 if p[0] == d else 0.0 for p in pairs] + [0.0] * P); lo.append(0); hi.append(capacity[d])
    for k in range(P):  # tonnes fit in the trucks sent
        r = [0.0] * (2 * P); r[k] = 1.0; r[P + k] = -TRUCK_TONNES
        rows.append(r); lo.append(-np.inf); hi.append(0)
    res = milp(c, constraints=LinearConstraint(np.array(rows), lo, hi), integrality=integrality,
               bounds=Bounds(np.zeros(2 * P), np.full(2 * P, np.inf)))
    if not res.success:
        return {"feasible": False}
    x, n = res.x[:P], np.round(res.x[P:])
    flows = [{"depot": d, "town": t, "tonnes": round(float(x[k]), 1), "trucks": int(n[k]), "km_one_way": km(d, t),
              "cost": round(float(n[k]) * trip_cost(d, t))} for k, (d, t) in enumerate(pairs) if x[k] > 1e-6]
    return {"feasible": True, "cost": round(float(res.fun)), "trucks": int(n.sum()), "flows": flows}


def nearest_depot_rule(capacity: dict[str, float]) -> dict:
    """The rule of thumb: each town from its nearest depot; a depot that runs out sends the rest from the other."""
    left = dict(capacity)
    flows = []
    for t in sorted(TOWNS, key=lambda t: min(km(d, t) for d in capacity)):  # closest towns first
        need = TOWNS[t][2]
        for d in sorted(capacity, key=lambda d: km(d, t)):
            take = min(need, left[d])
            if take > 0:
                trucks = math.ceil(take / TRUCK_TONNES)
                flows.append({"depot": d, "town": t, "tonnes": take, "trucks": trucks, "km_one_way": km(d, t),
                              "cost": round(trucks * trip_cost(d, t))})
                left[d] -= take
                need -= take
            if need <= 0:
                break
        if need > 0:
            return {"feasible": False}
    return {"feasible": True, "cost": sum(f["cost"] for f in flows), "trucks": sum(f["trucks"] for f in flows), "flows": flows}


def main() -> None:
    demand = sum(v[2] for v in TOWNS.values())
    scenarios = []
    for fc in range(0, 601, 50):
        cap = {"Gaborone": DEPOTS["Gaborone"], "Francistown": fc}
        opt, rule = solve(cap), nearest_depot_rule(cap)
        scenarios.append({"francistown_capacity": fc, "optimal": opt, "rule": rule})
    base = next(s for s in scenarios if s["francistown_capacity"] == DEPOTS["Francistown"])
    feasible = [s for s in scenarios if s["optimal"]["feasible"]]
    # The value of 50 more tonnes of Francistown space at today's capacity.
    nxt = next(s for s in scenarios if s["francistown_capacity"] == DEPOTS["Francistown"] + 50)
    data = {
        "simulated": True,
        "assumptions": {"truck_tonnes": TRUCK_TONNES, "pula_per_km": PULA_PER_KM, "road_factor": ROAD_FACTOR},
        "towns": [{"name": k, "lat": v[0], "lon": v[1], "demand": v[2]} for k, v in TOWNS.items()],
        "depots": DEPOTS, "demand": demand, "scenarios": scenarios,
        "figures": {
            "demand": demand, "towns": len(TOWNS),
            "optimal_cost": base["optimal"]["cost"], "rule_cost": base["rule"]["cost"],
            "saving": base["rule"]["cost"] - base["optimal"]["cost"],
            "saving_pct": round(100 * (base["rule"]["cost"] - base["optimal"]["cost"]) / base["rule"]["cost"], 1),
            "saving_year": 52 * (base["rule"]["cost"] - base["optimal"]["cost"]),
            "optimal_trucks": base["optimal"]["trucks"], "rule_trucks": base["rule"]["trucks"],
            "min_francistown_feasible": min(s["francistown_capacity"] for s in feasible),
            "value_of_50t": base["optimal"]["cost"] - nxt["optimal"]["cost"],
        },
    }
    (HERE / "data.json").write_text(json.dumps(data, indent=1))
    for s in scenarios:
        o, r = s["optimal"], s["rule"]
        print(s["francistown_capacity"], o.get("cost"), r.get("cost"), o.get("trucks"), r.get("trucks"))
    print(data["figures"])


if __name__ == "__main__":
    main()
