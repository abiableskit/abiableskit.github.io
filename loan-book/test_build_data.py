"""Checks for the loan book: balances behave, the numbers are in range, and the alarms find the designed change."""
import build_data as b

LOANS, EVENTS = b.simulate()
DATA = b.build(LOANS, EVENTS)


def test_reproducible():
    loans, events = b.simulate()
    assert [l["id"] for l in loans] == [l["id"] for l in LOANS] and len(events) == len(EVENTS)


def test_no_payment_before_issue_and_none_after_closing():
    issued = {l["id"]: l["issued"] for l in LOANS}
    closed = {}
    for e in EVENTS:
        assert e["month"] > issued[e["loan"]]
        assert e["loan"] not in closed, "a loan had activity after it was repaid or written off"
        if e["balance"] == 0 or e["written_off"]:
            closed[e["loan"]] = e["month"]


def test_never_pays_more_than_owed():
    for e in EVENTS:
        assert 0 <= e["paid"] <= e["due"] + 0.01


def test_repaid_loans_paid_in_full():
    paid = {}
    for e in EVENTS:
        paid[e["loan"]] = paid.get(e["loan"], 0) + e["paid"]
    for l in LOANS:
        if l["status"] == "repaid":
            assert abs(paid[l["id"]] - l["instalment"] * l["term"]) < 1


def test_numbers_in_range():
    f = DATA["figures"]
    assert 0 <= f["par30_latest"] <= 100
    assert f["payroll_par30_latest"] < f["cash_par30_latest"]
    assert 0 < f["collection_rate_2026"] <= 100


def test_vintage_rule_finds_the_relaxation():
    assert DATA["figures"]["change_detected"] == b.RELAXED_FROM


def test_first_payment_alarm_finds_it_before_par30():
    alarm = DATA["fpd_alarm"]
    assert alarm["first_vintage"] == b.RELAXED_FROM
    assert alarm["known"] < DATA["figures"]["par30_alarm"]


def test_no_alarm_on_payroll():
    assert b.fpd_alarm(DATA["fpd"], product="Payroll") is None


def test_missing_first_instalment_is_an_early_warning():
    ew = DATA["early_warning"]
    assert ew["write_off_if_missed_first"] > 5 * ew["write_off_if_paid_first"]


def test_scoring_tested_only_on_later_loans():
    sc = DATA["scoring"]
    assert sc["n_train"] > 0 and sc["n_test"] > 0
    assert "2026-01" in sc["method"]


def test_chosen_model_was_picked_on_2025_alone():
    sc = DATA["scoring"]
    assert sc["chosen"] == max(sc["results"], key=lambda k: sc["results"][k]["selection_auc"])


def test_score_ranks_better_than_guessing():
    sc = DATA["scoring"]
    lo, hi = sc["results"][sc["chosen"]]["test_auc_ci"]
    assert lo > 0.5 and lo <= sc["results"][sc["chosen"]]["test_auc"] <= hi
