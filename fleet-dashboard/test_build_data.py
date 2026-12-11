"""Checks for the fleet dashboard: the numbers add up and the exception rules find the designed problems only."""
import build_data as b

ROWS = b.simulate()
DATA = b.build(ROWS)


def test_reproducible():
    assert b.simulate() == ROWS


def test_one_row_per_truck_month():
    assert len(ROWS) == 24 * 12
    assert len({(r["truck"], r["month"]) for r in ROWS}) == len(ROWS)


def test_km_split_adds_up():
    for r in ROWS:
        assert r["km"] == r["loaded_km"] + r["empty_km"]
        assert 0 <= r["on_time"] <= r["deliveries"]
        assert r["days_worked"] <= r["days_available"]


def test_kpis_are_in_range():
    f = DATA["fleet"]
    assert 0 < f["empty_running_pct"] < 50       # at most every return leg empty
    assert 0 < f["utilisation_pct"] <= 100
    assert 0 < f["on_time_pct"] <= 100
    assert 25 < f["fuel_l_per_100km"] < 45


def test_fleet_kpi_matches_hand_calculation():
    km = sum(r["km"] for r in ROWS)
    assert abs(DATA["fleet"]["fuel_l_per_100km"] - 100 * sum(r["litres"] for r in ROWS) / km) < 0.01


def test_finds_the_designed_fuel_problem_and_only_that_truck():
    fuel = [e for e in DATA["exceptions"] if e["rule"] == "Fuel use"]
    assert [e["truck"] for e in fuel] == ["T07"]
    assert "2026-07" in fuel[0]["detail"]
    assert fuel[0]["cost_pula"] > 0


def test_finds_the_breakdown_truck_and_only_that_truck():
    util = [e for e in DATA["exceptions"] if e["rule"] == "Utilisation"]
    assert [e["truck"] for e in util] == ["T15"]


def test_flags_route_c_only_for_route_problems():
    route_rules = [e for e in DATA["exceptions"] if e["truck"] == "All on route"]
    assert {e["route"] for e in route_rules} == {"C"}


def test_figures_match_exceptions():
    assert DATA["figures"]["n_exceptions"] == len(DATA["exceptions"])
    assert DATA["figures"]["exceptions_cost"] == sum(e["cost_pula"] or 0 for e in DATA["exceptions"])


def test_consecutive_months():
    assert b.consecutive(["2026-01", "2026-02", "2026-04"]) == 2
    assert b.consecutive(["2026-12", "2027-01"]) == 2
    assert b.consecutive([]) == 0


def test_anomaly_detector_never_sees_the_answers():
    import inspect, anomaly
    src = inspect.getsource(anomaly.IsolationForest.fit)  # unsupervised: fit takes no labels
    assert "y=None" in src.replace(" ", "")


def test_anomaly_ranking_beats_chance_and_finds_both_trucks_first():
    a = b.build(b.simulate())["anomaly"]
    assert a["average_precision"] > 3 * a["base_rate_pct"] / 100
    assert {r["truck"] for r in a["truck_ranking"][:2]} == {"T07", "T15"}
