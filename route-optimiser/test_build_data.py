"""Checks for the route optimiser: every plan is valid, and the optimiser never does worse than the rule of thumb."""
import itertools

import pytest

import build_data as b

CAPS = [{"Gaborone": 900, "Francistown": fc} for fc in (100, 250, 400, 600)]


@pytest.mark.parametrize("cap", CAPS)
@pytest.mark.parametrize("plan", [b.solve, b.nearest_depot_rule])
def test_plan_is_valid(cap, plan):
    p = plan(cap)
    assert p["feasible"]
    for t, (_, _, demand) in b.TOWNS.items():
        assert abs(sum(f["tonnes"] for f in p["flows"] if f["town"] == t) - demand) < 0.01
    for d, c in cap.items():
        assert sum(f["tonnes"] for f in p["flows"] if f["depot"] == d) <= c + 0.01
    for f in p["flows"]:
        assert f["tonnes"] <= f["trucks"] * b.TRUCK_TONNES + 0.01
    assert abs(p["cost"] - sum(f["cost"] for f in p["flows"])) <= len(p["flows"])  # rounding only


@pytest.mark.parametrize("cap", CAPS)
def test_optimiser_never_worse_than_rule(cap):
    assert b.solve(cap)["cost"] <= b.nearest_depot_rule(cap)["cost"]


def test_infeasible_when_capacity_is_short():
    assert not b.solve({"Gaborone": 900, "Francistown": 50})["feasible"]


def test_distance_is_symmetric_and_plausible():
    assert b.km("Gaborone", "Francistown") == b.km("Francistown", "Gaborone")
    assert 400 < b.km("Gaborone", "Francistown") < 600   # estimated road distance


def test_optimal_on_a_tiny_problem_by_brute_force():
    """Check the solver against every possible whole-truck split on a two-town problem."""
    saved = dict(b.TOWNS)
    try:
        b.TOWNS.clear()
        b.TOWNS.update({"Palapye": saved["Palapye"], "Serowe": saved["Serowe"],
                        "Gaborone": saved["Gaborone"][:2] + (0,), "Francistown": saved["Francistown"][:2] + (0,)})
        cap = {"Gaborone": 100, "Francistown": 100}
        best = None
        for gp, gs in itertools.product(range(0, 86), range(0, 76)):
            fp, fs = 85 - gp, 75 - gs
            if gp + gs > 100 or fp + fs > 100:
                continue
            cost = sum(-(-t // b.TRUCK_TONNES) * b.trip_cost(d, town) for d, town, t in
                       [("Gaborone", "Palapye", gp), ("Gaborone", "Serowe", gs), ("Francistown", "Palapye", fp), ("Francistown", "Serowe", fs)])
            best = cost if best is None else min(best, cost)
        assert abs(b.solve(cap)["cost"] - best) <= 1
    finally:
        b.TOWNS.clear()
        b.TOWNS.update(saved)
