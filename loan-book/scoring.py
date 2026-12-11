"""Credit scoring: could the lender have told risky applicants apart at the point of application?

The simulator decides who is risky. Real lenders never see that; they see an application form. So each simulated loan is
given the details a microlender in Botswana typically collects (income, existing debt repayments, months with the
current employer, earlier loans repaid with the lender), drawn so that risky borrowers *tend* to look worse but overlap
heavily with reliable ones. The form details use their own random seed, so adding them changes nothing else on the page.

Method, fixed before looking at the 2026 results:
  * Target: "bad" = two or more instalments behind within the first four months (the same definition as the vintages).
  * Train on loans issued in 2025. Choose between a simple affordability rule, logistic regression and gradient boosting
    by 5-fold cross-validated ROC AUC on 2025 only.
  * Score once on loans issued January to August 2026 (old enough to judge), which includes the months after the credit
    checks were relaxed. Report AUC with a bootstrap 95% interval.
Because the form details were generated from the simulated risk, a good score here shows the method works; it does not
show how well these particular details predict default for a real lender.
"""
from __future__ import annotations

import math
import random

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FORM_SEED = 1007
FEATURES = ["income", "debt_to_income", "instalment_to_income", "months_employed", "prior_loans_repaid", "amount", "term", "is_cash"]
LABELS = {"income": "Monthly income", "debt_to_income": "Existing debt repayments ÷ income",
          "instalment_to_income": "New instalment ÷ income", "months_employed": "Months with current employer",
          "prior_loans_repaid": "Earlier loans repaid with the lender", "amount": "Amount borrowed", "term": "Term (months)",
          "is_cash": "Cash loan (not payroll)"}
LOSS_GIVEN_BAD = 0.5   # share of the amount lost on a bad loan, after recoveries: an assumption, shown on the page


def add_application_details(loans: list[dict]) -> None:
    rng = random.Random(FORM_SEED)
    for l in loans:
        r, payroll = l["risky"], l["product"] == "Payroll"
        median = (8_500 if payroll else 5_500) * (0.72 if r else 1.0)
        l["income"] = round(math.exp(rng.gauss(math.log(median), 0.45)), -1)
        l["debt_to_income"] = round(min(0.85, max(0.0, rng.gauss(0.36 if r else 0.24, 0.12))), 3)
        l["instalment_to_income"] = round(l["instalment"] / l["income"], 3)
        l["months_employed"] = max(1, round(rng.expovariate(1 / (26 if r else 54))))
        l["prior_loans_repaid"] = min(6, int(rng.expovariate(1 / (0.5 if r else 1.3))))


def _xy(group):
    X = np.array([[l["income"], l["debt_to_income"], l["instalment_to_income"], l["months_employed"],
                   l["prior_loans_repaid"], l["amount"], l["term"], 1.0 if l["product"] == "Cash" else 0.0] for l in group])
    y = np.array([1 if l["_bad_early"] else 0 for l in group])
    return X, y


def affordability_rule(X):
    """The rule many lenders use: score by how stretched the applicant is. Higher = riskier."""
    return X[:, 1] + X[:, 2]


def _boot_auc(y, s, n=1000, seed=3):
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() != y[i].max():
            vals.append(roc_auc_score(y[i], s[i]))
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)]


def score(loans: list[dict], months: list[str], relaxed_from: str) -> dict:
    add_application_details(loans)
    train = [l for l in loans if l["issued"] < "2026-01"]
    last_judgeable = months[len(months) - 1 - 4]
    test = [l for l in loans if "2026-01" <= l["issued"] <= last_judgeable]
    Xtr, ytr = _xy(train)
    Xte, yte = _xy(test)

    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    models = {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        "Gradient boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, random_state=0),
    }
    selection = {"Affordability rule": round(float(roc_auc_score(ytr, affordability_rule(Xtr))), 3)}
    for name, m in models.items():
        selection[name] = round(float(cross_val_score(m, Xtr, ytr, cv=cv, scoring="roc_auc").mean()), 3)
    chosen = max(selection, key=selection.get)

    test_scores = {"Affordability rule": affordability_rule(Xte)}
    for name, m in models.items():
        m.fit(Xtr, ytr)
        test_scores[name] = m.predict_proba(Xte)[:, 1]
    results = {k: {"selection_auc": selection[k], "test_auc": round(float(roc_auc_score(yte, s)), 3), "test_auc_ci": _boot_auc(yte, s)}
               for k, s in test_scores.items()}

    # What the chosen score says about each feature: logistic coefficients on standardised inputs (direction and size).
    lr = models["Logistic regression"]
    coefs = lr.named_steps["logisticregression"].coef_[0]
    drivers = sorted(({"feature": LABELS[f], "weight": round(float(c), 2)} for f, c in zip(FEATURES, coefs)),
                     key=lambda d: -abs(d["weight"]))

    s = test_scores[chosen]
    # Shown as a 0-1000 score by rank (higher = safer): a cut-off of 200 declines the riskiest fifth of applicants.
    order = np.argsort(np.argsort(-s))          # 0 = riskiest
    rows = []
    for l, rk, bad in zip(test, order, yte):
        rows.append([int(round(1000 * rk / (len(test) - 1))), int(bad), int(l["amount"]), l["term"],
                     1 if l["product"] == "Cash" else 0, 1 if l["issued"] >= relaxed_from else 0])
    rows.sort(key=lambda r: -r[0])
    profit = lambda r: -LOSS_GIVEN_BAD * r[2] if r[1] else 0.03 * r[3] * r[2]
    base = sum(profit(r) for r in rows)
    best = max(range(0, 910, 10), key=lambda c: sum(profit(r) for r in rows if r[0] >= c))
    dec = [r for r in rows if r[0] < best]
    best_cut = {"cut": best, "profit_gain": round(sum(profit(r) for r in rows if r[0] >= best) - base),
                "declined": len(dec), "bad_declined": sum(r[1] for r in dec), "bad_total": int(yte.sum())}
    return {
        "best_cut": best_cut,
        "method": "Train on 2025 loans, choose by 5-fold cross-validated AUC on 2025, score once on loans issued "
                  f"2026-01 to {last_judgeable}.",
        "n_train": len(train), "n_test": len(test), "bad_rate_train": round(100 * ytr.mean(), 1), "bad_rate_test": round(100 * yte.mean(), 1),
        "chosen": chosen, "results": results, "drivers": drivers, "loss_given_bad": LOSS_GIVEN_BAD,
        "flat_rate_per_month": 0.03,
        "row_fields": ["score", "bad", "amount", "term", "cash", "after_relaxed"], "rows": rows,
        "features": [LABELS[f] for f in FEATURES],
    }
