"""Fleet dashboard: simulate a year of trips for a fictional trucking firm and compute the six fleet numbers.

The company (Kgosi Haulage) and every trip are simulated. Real fleet data is private, so the simulator is built to
behave like a real fleet, with three problems designed into it for the dashboard to find:

  * truck T07 starts using about 22% more fuel from July (a leak, theft or an engine fault);
  * truck T15 is off the road far more often than the rest (repeated breakdowns);
  * Route C, the cross-border run, comes back empty most of the time and is late more often (border delays).

Everything else is ordinary random variation. The page must find the designed problems from the numbers alone,
using the exception rules below, and must not flag trucks that are merely unlucky.

An Isolation Forest (anomaly.py) then checks whether machine learning, with no hand-written rules, finds the same trucks.

Run:  python build_data.py     (writes data.json and fleet_monthly.csv; needs numpy and scikit-learn for the anomaly section)
"""
from __future__ import annotations

import csv
import json
import random
import statistics
from calendar import monthrange
from pathlib import Path

import anomaly

HERE = Path(__file__).parent
SEED = 2026
YEAR = 2026

# Modelling assumptions. They are not market prices; change them to a client's own figures.
DIESEL_PULA_PER_LITRE = 15.00
REVENUE_PULA_PER_LOADED_KM = 22.00
MAINTENANCE_PULA_PER_KM = 2.80
FIXED_PULA_PER_TRUCK_MONTH = 28_000  # driver, insurance, licence, finance

ROUTES = {
    # name: (one-way km, trips per working day, chance of a return load, chance on time)
    "A": {"label": "Route A · long haul north", "km": 430, "trips_per_day": 0.5, "backhaul": 0.55, "on_time": 0.93},
    "B": {"label": "Route B · Gaborone regional", "km": 150, "trips_per_day": 1.5, "backhaul": 0.30, "on_time": 0.94},
    "C": {"label": "Route C · cross-border", "km": 360, "trips_per_day": 0.55, "backhaul": 0.15, "on_time": 0.80},
}
TRUCKS = [f"T{i:02d}" for i in range(1, 25)]
ROUTE_OF = {t: "ABC"[i % 3] for i, t in enumerate(TRUCKS)}

# Exception rules the dashboard applies. A client would tune these.
RULES = {
    "fuel_vs_fleet": 1.10,      # fuel use more than 10% above the fleet median for its route, 2+ months in a row
    "utilisation_min": 70.0,     # % of available days worked
    "empty_running_max": 40.0,   # % of km driven empty (50% = every return leg empty)
    "on_time_min": 85.0,         # % of deliveries on time
}


def simulate(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    factor = {t: rng.gauss(1.0, 0.03) for t in TRUCKS}  # each truck's normal fuel efficiency
    rows = []
    for month in range(1, 13):
        days = monthrange(YEAR, month)[1]
        available = days - 4  # four rest days a month
        for t in TRUCKS:
            r = ROUTES[ROUTE_OF[t]]
            p_work = 0.62 if t == "T15" else 0.90
            worked = sum(rng.random() < p_work for _ in range(available))
            trips = int(worked * r["trips_per_day"] + rng.random())
            loaded_km = empty_km = deliveries = on_time = 0
            for _ in range(trips):
                loaded_km += r["km"]
                deliveries += 1
                on_time += rng.random() < r["on_time"]
                if rng.random() < r["backhaul"]:
                    loaded_km += r["km"]
                    deliveries += 1
                    on_time += rng.random() < r["on_time"]
                else:
                    empty_km += r["km"]
            f = factor[t] * (1.22 if t == "T07" and month >= 7 else 1.0)
            litres = (loaded_km * 0.40 + empty_km * 0.30) * f * rng.gauss(1.0, 0.015)
            km = loaded_km + empty_km
            revenue = loaded_km * REVENUE_PULA_PER_LOADED_KM
            running = litres * DIESEL_PULA_PER_LITRE + km * MAINTENANCE_PULA_PER_KM
            rows.append({
                "month": f"{YEAR}-{month:02d}", "truck": t, "route": ROUTE_OF[t], "days_available": available,
                "days_worked": worked, "trips": trips, "km": km, "loaded_km": loaded_km, "empty_km": empty_km,
                "litres": round(litres, 1), "deliveries": deliveries, "on_time": on_time,
                "revenue": round(revenue, 2), "running_cost": round(running, 2),
                "total_cost": round(running + FIXED_PULA_PER_TRUCK_MONTH, 2),
            })
    return rows


def kpis(rows: list[dict]) -> dict:
    """The six fleet numbers for any group of truck-months."""
    s = lambda k: sum(r[k] for r in rows)
    km = s("km")
    return {
        "cost_per_km": s("total_cost") / km if km else None,
        "fuel_l_per_100km": 100 * s("litres") / km if km else None,
        "empty_running_pct": 100 * s("empty_km") / km if km else None,
        "utilisation_pct": 100 * s("days_worked") / s("days_available"),
        "on_time_pct": 100 * s("on_time") / s("deliveries") if s("deliveries") else None,
        "revenue_per_truck": s("revenue") / len({r["truck"] for r in rows}),
    }


def fuel_flags(rows: list[dict]) -> dict[str, list[str]]:
    """Months where a truck's fuel use is above the rule threshold vs the median of trucks on its route."""
    by = {}
    for month in sorted({r["month"] for r in rows}):
        for route in ROUTES:
            group = [r for r in rows if r["month"] == month and r["route"] == route and r["km"]]
            med = statistics.median(100 * r["litres"] / r["km"] for r in group)
            for r in group:
                if 100 * r["litres"] / r["km"] > med * RULES["fuel_vs_fleet"]:
                    by.setdefault(r["truck"], []).append(month)
    return by


def consecutive(months: list[str]) -> int:
    best = run = 0
    prev = None
    for m in sorted(months):
        y, mo = map(int, m.split("-"))
        idx = y * 12 + mo
        run = run + 1 if prev is not None and idx == prev + 1 else 1
        best = max(best, run)
        prev = idx
    return best


def exceptions(rows: list[dict]) -> list[dict]:
    out = []
    flagged_fuel = fuel_flags(rows)
    for t in TRUCKS:
        mine = [r for r in rows if r["truck"] == t]
        k = kpis(mine)
        months = flagged_fuel.get(t, [])
        if consecutive(months) >= 2:
            first = sorted(months)[0]
            before = [r for r in mine if r["month"] < first]
            after = [r for r in mine if r["month"] >= first]
            # Excess litres: what the truck burned after the change vs its own earlier rate on the same kilometres.
            base_rate = sum(r["litres"] for r in before) / sum(r["km"] for r in before)
            excess = sum(r["litres"] for r in after) - base_rate * sum(r["km"] for r in after)
            out.append({"truck": t, "route": ROUTE_OF[t], "rule": "Fuel use", "kind": "Extra diesel bought",
                        "detail": f"above its route median by more than 10% in {len(months)} months from {first}",
                        "cost_pula": round(excess * DIESEL_PULA_PER_LITRE)})
        if k["utilisation_pct"] < RULES["utilisation_min"]:
            # Lost revenue: days not worked compared with the fleet's normal utilisation, at this truck's revenue per day.
            fleet_util = kpis([r for r in rows if r["truck"] != t])["utilisation_pct"] / 100
            per_day = sum(r["revenue"] for r in mine) / sum(r["days_worked"] for r in mine)
            lost_days = fleet_util * sum(r["days_available"] for r in mine) - sum(r["days_worked"] for r in mine)
            out.append({"truck": t, "route": ROUTE_OF[t], "rule": "Utilisation", "kind": "Revenue lost to days off the road",
                        "detail": f"worked {k['utilisation_pct']:.0f}% of available days (rule: at least {RULES['utilisation_min']:.0f}%)",
                        "cost_pula": round(lost_days * per_day)})
    for route, info in ROUTES.items():
        k = kpis([r for r in rows if r["route"] == route])
        if k["empty_running_pct"] > RULES["empty_running_max"]:
            mine = [r for r in rows if r["route"] == route]
            # Opportunity: extra margin if a quarter of the empty return legs carried a load. A loaded km earns
            # revenue but burns 0.10 litres more than an empty km (0.40 vs 0.30 in the simulator).
            margin_per_km = REVENUE_PULA_PER_LOADED_KM - 0.10 * DIESEL_PULA_PER_LITRE
            opp = 0.25 * sum(r["empty_km"] for r in mine) * margin_per_km
            out.append({"truck": "All on route", "route": route, "rule": "Empty running", "kind": "Extra margin if 1 in 4 empty returns found a load",
                        "detail": f"{k['empty_running_pct']:.0f}% of km driven empty (rule: at most {RULES['empty_running_max']:.0f}%)",
                        "cost_pula": round(opp)})
        if k["on_time_pct"] < RULES["on_time_min"]:
            out.append({"truck": "All on route", "route": route, "rule": "On-time delivery", "kind": "Customer risk (not priced)",
                        "detail": f"{k['on_time_pct']:.0f}% on time (rule: at least {RULES['on_time_min']:.0f}%)",
                        "cost_pula": None})
    return out


def build(rows: list[dict]) -> dict:
    months = sorted({r["month"] for r in rows})
    trucks = []
    for t in TRUCKS:
        k = kpis([r for r in rows if r["truck"] == t])
        trucks.append({"truck": t, "route": ROUTE_OF[t], **{key: round(v, 2) for key, v in k.items()}})
    fleet = {key: round(v, 2) for key, v in kpis(rows).items()}
    monthly = {
        "months": months,
        "fleet_fuel": [round(kpis([r for r in rows if r["month"] == m])["fuel_l_per_100km"], 2) for m in months],
        "t07_fuel": [round(kpis([r for r in rows if r["month"] == m and r["truck"] == "T07"])["fuel_l_per_100km"], 2) for m in months],
        "route_a_fuel": [round(kpis([r for r in rows if r["month"] == m and r["route"] == "A" and r["truck"] != "T07"])["fuel_l_per_100km"], 2) for m in months],
    }
    exc = exceptions(rows)
    return {
        "company": "Kgosi Haulage (fictional)", "year": YEAR, "simulated": True, "seed": SEED,
        "assumptions": {"diesel_pula_per_litre": DIESEL_PULA_PER_LITRE, "revenue_pula_per_loaded_km": REVENUE_PULA_PER_LOADED_KM,
                        "maintenance_pula_per_km": MAINTENANCE_PULA_PER_KM, "fixed_pula_per_truck_month": FIXED_PULA_PER_TRUCK_MONTH},
        "rules": RULES, "routes": {k: v["label"] for k, v in ROUTES.items()},
        "fleet": fleet, "trucks": trucks, "monthly": monthly, "exceptions": exc,
        # Every truck-month, compact, so the page can recompute everything when a visitor changes an assumption.
        "row_fields": ["month", "truck", "days_available", "days_worked", "km", "loaded_km", "empty_km", "litres", "deliveries", "on_time"],
        "rows": [[months.index(r["month"]), TRUCKS.index(r["truck"]), r["days_available"], r["days_worked"], r["km"], r["loaded_km"],
                  r["empty_km"], r["litres"], r["deliveries"], r["on_time"]] for r in rows],
        "truck_ids": TRUCKS, "route_of": ROUTE_OF,
        "anomaly": anomaly.detect(rows, TRUCKS),
        "figures": {
            "n_trucks": len(TRUCKS), "n_trips": sum(r["trips"] for r in rows), "km": sum(r["km"] for r in rows),
            "n_exceptions": len(exc), "exceptions_cost": sum(e["cost_pula"] or 0 for e in exc),
        },
    }


def main() -> None:
    rows = simulate()
    with open(HERE / "fleet_monthly.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    data = build(rows)
    (HERE / "data.json").write_text(json.dumps(data, indent=1))
    print(f"{len(rows)} truck-months; {data['figures']['n_exceptions']} exceptions worth "
          f"P{data['figures']['exceptions_cost']:,}")
    for e in data["exceptions"]:
        print(" ", e)


if __name__ == "__main__":
    main()
