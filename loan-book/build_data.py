"""Loan book dashboard: simulate two years of a fictional microlender and compute its loan book numbers.

Tshwaragano Cash Loans is fictional and every loan is simulated; real loan books are confidential. The simulator mixes
mostly reliable borrowers with a smaller group who fall behind, on two products:

  * Payroll loans, repaid by deduction from salary (few defaults);
  * Cash loans, repaid at the branch (more defaults).

One problem is designed in for the dashboard to find: from March 2026 the lender relaxed its affordability checks on
Cash loans, so more risky borrowers got through. The book still looks fine for months, because new loans have not had
time to go bad. The vintage view and the early-warning rule should catch it long before PAR30 does.

A credit-scoring model (scoring.py) then asks whether the risky applicants could have been spotted at application.

Run:  python build_data.py     (writes data.json and loans.csv; needs numpy and scikit-learn for the scoring section)
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

import scoring

HERE = Path(__file__).parent
SEED = 7
START, END = (2025, 1), (2026, 12)
RELAXED_FROM = "2026-03"

# Modelling assumptions, not market rates. A client would supply their own pricing and costs.
FLAT_RATE_PER_MONTH = 0.03           # flat interest charged on the original amount, per month
OPERATING_COST_PER_MONTH = 95_000    # branches, staff, systems (pula)
WRITE_OFF_AFTER_MISSED = 4           # four missed instalments, about 120 days past due

PRODUCTS = {
    # loans issued a month, share of risky borrowers, typical amount range, terms (months)
    "Payroll": {"per_month": 70, "risky": 0.03, "amount": (2_000, 12_000), "terms": (6, 12)},
    "Cash": {"per_month": 50, "risky": 0.10, "amount": (1_000, 6_000), "terms": (3, 6)},
}
RISKY_SHARE_RELAXED = 0.24   # Cash loans issued after the checks were relaxed
P_PAY_GOOD, P_PAY_RISKY = 0.985, 0.45
P_CURE = 0.35                # a borrower who is behind clears all arrears in a month


def months(start=START, end=END) -> list[str]:
    out, (y, m) = [], start
    while (y, m) <= end:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


MONTHS = months()


def simulate(seed: int = SEED) -> tuple[list[dict], list[dict]]:
    """Returns (loans, events). Each event is one loan in one month: what was due, paid, and its state after."""
    rng = random.Random(seed)
    loans, events = [], []
    for i_issue, issue in enumerate(MONTHS):
        for product, p in PRODUCTS.items():
            risky_share = RISKY_SHARE_RELAXED if product == "Cash" and issue >= RELAXED_FROM else p["risky"]
            for _ in range(p["per_month"] + rng.randint(-8, 8)):
                amount = round(rng.uniform(*p["amount"]), -2)
                term = rng.choice(p["terms"])
                instalment = round(amount * (1 + FLAT_RATE_PER_MONTH * term) / term, 2)
                risky = rng.random() < risky_share
                loan = {"id": f"L{len(loans) + 1:05d}", "issued": issue, "product": product, "amount": amount, "term": term,
                        "instalment": instalment, "risky": risky, "status": "open", "max_missed": 0, "missed_first": None}
                loans.append(loan)
                paid_n, missed = 0, 0
                for month in MONTHS[i_issue + 1:]:
                    if loan["status"] != "open":
                        break
                    due = instalment * (1 + missed)
                    p_pay = P_PAY_RISKY if risky else P_PAY_GOOD
                    if rng.random() < p_pay:
                        # A cure clears the arrears too; never pay beyond the instalments still owed.
                        n = 1 + missed if missed and rng.random() < P_CURE else 1
                        n = min(n, term - paid_n)
                        missed = missed - (n - 1)
                        paid, paid_n = instalment * n, paid_n + n
                    else:
                        paid, missed = 0.0, missed + 1
                    if loan["missed_first"] is None:
                        loan["missed_first"] = paid == 0
                    loan["max_missed"] = max(loan["max_missed"], missed)
                    remaining = round(instalment * (term - paid_n), 2)
                    if paid_n >= term:
                        loan["status"], remaining = "repaid", 0.0
                    elif missed >= WRITE_OFF_AFTER_MISSED:
                        loan["status"] = "written_off"
                    events.append({"loan": loan["id"], "month": month, "product": product, "due": round(due, 2),
                                   "paid": round(paid, 2), "missed": missed, "balance": remaining,
                                   "written_off": remaining if loan["status"] == "written_off" else 0.0})
    return loans, events


def snapshot(events: list[dict], product: str | None = None) -> list[dict]:
    """Month-end numbers for the whole book or one product."""
    out = []
    for month in MONTHS:
        ev = [e for e in events if e["month"] == month and (product is None or e["product"] == product)]
        live = [e for e in ev if not e["written_off"] and e["balance"] > 0]
        bal = sum(e["balance"] for e in live)
        # PAR30: an instalment more than 30 days late, i.e. two or more missed instalments at month end.
        at_risk = sum(e["balance"] for e in live if e["missed"] >= 2)
        due, paid = sum(e["due"] for e in ev), sum(e["paid"] for e in ev)
        out.append({"month": month, "balance": round(bal), "par30": round(100 * at_risk / bal, 2) if bal else None,
                    "collection_rate": round(100 * paid / due, 2) if due else None,
                    "written_off": round(sum(e["written_off"] for e in ev))})
    return out


def vintages(loans: list[dict], months_on_book: int = 4) -> list[dict]:
    """Share of each month's Cash and Payroll loans that were ever two instalments behind (about 60+ days) within
    their first `months_on_book` months. Vintages too young to have had that long are left out."""
    out = []
    last = MONTHS.index(MONTHS[-1])
    for i, issue in enumerate(MONTHS):
        if last - i < months_on_book:
            continue
        row = {"issued": issue}
        for product in PRODUCTS:
            group = [l for l in loans if l["issued"] == issue and l["product"] == product]
            row[product] = round(100 * sum(l["_bad_early"] for l in group) / len(group), 2)
        out.append(row)
    return out


def mark_early_bad(loans: list[dict], events: list[dict], months_on_book: int = 4) -> None:
    by_loan = {}
    for e in events:
        by_loan.setdefault(e["loan"], []).append(e)
    for l in loans:
        first = by_loan.get(l["id"], [])[:months_on_book]
        l["_bad_early"] = any(e["missed"] >= 2 for e in first)


def early_warning(loans: list[dict], events: list[dict]) -> dict:
    """Of loans old enough to judge, how many missed the first instalment, and how often those were written off."""
    seasoned = [l for l in loans if MONTHS.index(l["issued"]) <= len(MONTHS) - 1 - 8 and l["missed_first"] is not None]
    miss = [l for l in seasoned if l["missed_first"]]
    pay = [l for l in seasoned if not l["missed_first"]]
    rate = lambda g: 100 * sum(l["status"] == "written_off" for l in g) / len(g)
    return {"n_seasoned": len(seasoned), "n_missed_first": len(miss),
            "write_off_if_missed_first": round(rate(miss), 1), "write_off_if_paid_first": round(rate(pay), 1),
            "times_more_likely": round(rate(miss) / rate(pay), 1)}


def detect_change(vint: list[dict], product: str = "Cash", window: int = 3, ratio: float = 1.5) -> str | None:
    """First vintage whose bad rate, and the average of it and the next two, are both more than 1.5 times the average
    of all earlier vintages. Needing three vintages stops one unlucky month from raising the alarm."""
    vals = [v[product] for v in vint]
    for i in range(6, len(vals) - window + 1):
        recent = sum(vals[i:i + window]) / window
        before = sum(vals[:i]) / i
        if vals[i] > ratio * before and recent > ratio * before:
            return vint[i]["issued"]
    return None


def first_payment_misses(loans: list[dict]) -> list[dict]:
    """Share of each month's loans that missed their very first instalment. Known one month after issue."""
    out = []
    for issue in MONTHS:
        row = {"issued": issue}
        for product in PRODUCTS:
            g = [l for l in loans if l["issued"] == issue and l["product"] == product and l["missed_first"] is not None]
            row[product] = round(100 * sum(l["missed_first"] for l in g) / len(g), 2) if g else None
        if row["Cash"] is not None:
            out.append(row)
    return out


def fpd_alarm(fpd: list[dict], product: str = "Cash", ratio: float = 1.5, trailing: int = 12, min_gap: float = 4.0) -> dict | None:
    """Raise the alarm when two vintages in a row miss their first instalment more than 1.5 times as often as the
    average of the 12 vintages before them and at least 4 percentage points above it (so a product with very few
    misses doesn't alarm on one or two extra). Returns the first bad vintage and the month the alarm could be raised."""
    vals = [r[product] for r in fpd]
    for i in range(6, len(vals) - 1):
        base = sum(vals[max(0, i - trailing):i]) / len(vals[max(0, i - trailing):i])
        bar = max(ratio * base, base + min_gap)
        if vals[i] > bar and vals[i + 1] > bar:
            second = fpd[i + 1]["issued"]
            known = MONTHS[MONTHS.index(second) + 1]
            return {"first_vintage": fpd[i]["issued"], "known": known, "baseline_pct": round(base, 1),
                    "threshold_pct": round(bar, 1)}
    return None


def build(loans, events) -> dict:
    mark_early_bad(loans, events)
    book = snapshot(events)
    prod = {p: snapshot(events, p) for p in PRODUCTS}
    vint = vintages(loans)
    issued_amount = sum(l["amount"] for l in loans)
    term_of = {l["id"]: l["term"] for l in loans}
    # Interest share of every pula collected: with flat interest, each instalment is principal and interest in the
    # same proportion as the whole loan.
    interest = sum(e["paid"] * (1 - 1 / (1 + FLAT_RATE_PER_MONTH * term_of[e["loan"]])) for e in events)
    avg_bal = sum(b["balance"] for b in book) / len(book)
    w_off = sum(b["written_off"] for b in book)
    change = detect_change(vint)
    fpd = first_payment_misses(loans)
    alarm = fpd_alarm(fpd)
    # When would PAR30 alone have raised the alarm? First month Cash PAR30 is 1.5x its 2025 average.
    base = [s["par30"] for s in prod["Cash"] if s["month"] < "2026-01" and s["par30"] is not None]
    base_avg = sum(base) / len(base)
    par_alarm = next((s["month"] for s in prod["Cash"] if s["month"] >= "2026-01" and s["par30"] and s["par30"] > 1.5 * base_avg), None)
    return {
        "company": "Tshwaragano Cash Loans (fictional)", "simulated": True, "seed": SEED, "relaxed_from": RELAXED_FROM,
        "assumptions": {"flat_rate_per_month_pct": FLAT_RATE_PER_MONTH * 100, "operating_cost_per_month": OPERATING_COST_PER_MONTH,
                        "write_off_after_missed": WRITE_OFF_AFTER_MISSED},
        "months": MONTHS,
        "scoring": scoring.score(loans, MONTHS, RELAXED_FROM),
        "book": book, "products": prod, "vintages": vint, "fpd": fpd, "fpd_alarm": alarm, "early_warning": early_warning(loans, events),
        "figures": {
            "n_loans": len(loans), "issued_amount": issued_amount,
            "par30_latest": book[-1]["par30"], "cash_par30_latest": prod["Cash"][-1]["par30"], "payroll_par30_latest": prod["Payroll"][-1]["par30"],
            "write_off_rate_pct": round(100 * w_off / avg_bal / 2, 2),  # per year: two years of write-offs over the average book
            "yield_pct_per_year": round(100 * interest / avg_bal / 2, 1),
            "cost_per_loan": round(OPERATING_COST_PER_MONTH * len(MONTHS) / len(loans)),
            "collection_rate_2026": round(100 * sum(e["paid"] for e in events if e["month"] >= "2026-01") /
                                          sum(e["due"] for e in events if e["month"] >= "2026-01"), 1),
            "change_detected": change, "par30_alarm": par_alarm,
            "par30_alarm_threshold": round(1.5 * base_avg, 1),
            "fpd_alarm_known": alarm["known"] if alarm else None,
            "cash_loans_between_alarms": sum(1 for l in loans if l["product"] == "Cash" and alarm and par_alarm
                                             and alarm["known"] <= l["issued"] < par_alarm),
            "cash_base_bad_pct": round(sum(v["Cash"] for v in vint if v["issued"] < RELAXED_FROM) / len([v for v in vint if v["issued"] < RELAXED_FROM]), 1),
            "cash_relaxed_bad_pct": round(sum(v["Cash"] for v in vint if v["issued"] >= RELAXED_FROM) / max(1, len([v for v in vint if v["issued"] >= RELAXED_FROM])), 1),
        },
    }


def main() -> None:
    loans, events = simulate()
    data = build(loans, events)
    with open(HERE / "loans.csv", "w", newline="") as f:
        cols = ["id", "issued", "product", "amount", "term", "instalment", "status", "max_missed"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(loans)
    (HERE / "data.json").write_text(json.dumps(data, indent=1))
    print(json.dumps(data["figures"], indent=1))
    print(data["early_warning"])


if __name__ == "__main__":
    main()
