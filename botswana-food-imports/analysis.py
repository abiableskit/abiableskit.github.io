"""Botswana food and beverage imports: can recent history tell which import categories will rise?

Data: Statistics Botswana, "Botswana Food & Beverages Imports" reports, Table 3, January 2023 to August 2026
(data/monthly_imports_2023_2026.csv, built and checked by build_data.py): 14 HS chapters plus "Rest".

Question: will a category's import value be higher h months from now than it is this month? (h = 1, and h = 3 because
Statistics Botswana publishes about 2-3 months after the month ends, so only a 3-month view could be acted on.)

My design, which I fixed before looking at any test results:
  * Methods: two rules that need no training, logistic regression and random forest.
  * Selection period (target months March-August 2025): every method is scored; the best is chosen.
  * Test period (target months September 2025-August 2026, 12 months): scored once. Every prediction uses only data
    published before the month it predicts (expanding window, retrained each month).
  * Uncertainty: 95% intervals from a bootstrap that resamples whole months (predictions within a month are related).

    python analysis.py      # prints the results and writes data.json for the web page
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

warnings.filterwarnings("ignore", category=UserWarning)
HERE = Path(__file__).resolve().parent
# I choose the method on the selection period and score it once on the test period. If I picked the best
# model by looking at the test, the test score would be too optimistic.
SELECTION = ("2025-03", "2025-08")
TEST = ("2025-09", "2026-08")
# 2,000 bootstrap rounds is enough for the 95% interval to be stable from run to run.
N_BOOT = 2000

CHAPTER_NAMES = {  # HS chapter names, shortened for charts
    "02": "Meat", "04": "Dairy, eggs and honey", "07": "Vegetables", "08": "Fruit and nuts",
    "09": "Coffee, tea and spices", "10": "Cereals", "15": "Fats and oils", "16": "Meat and fish preparations",
    "17": "Sugar and confectionery", "19": "Cereal and bakery products", "20": "Vegetable and fruit preparations",
    "21": "Other food preparations", "22": "Beverages", "23": "Animal feed and food residues",
    "Rest": "All other food and beverages",
}
HEADLINE = {"month": "2026-08", "food_imports_m": 1190.1, "total_imports_m": 8214.5}  # August 2026 report, Table 1

NUMERIC = ["log_level", "change_1m", "change_2m", "gap_to_3m_avg", "gap_to_12m_avg", "same_month_last_year", "month_sin", "month_cos"]
# Two rules of thumb that need no training. A model is only worth using if it beats these.
RULES = {
    "Rule: what fell recovers": "gap_to_3m_avg",
    "Rule: same as last year": "same_month_last_year",
}


def load_panel() -> pd.DataFrame:
    d = pd.read_csv(HERE / "data" / "monthly_imports_2023_2026.csv", dtype={"chapter": str})
    d = d[d.chapter != "Total"]
    return d.pivot(index="month", columns="chapter", values="imports_million_pula").sort_index()


def build_rows(panel: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """One row per category and month t: what was known at t, and whether the value at t + horizon is higher."""
    # I work in logs so a change means a percentage: +P5m matters a lot for coffee and very little for cereals.
    logv = np.log(panel)
    months = list(panel.index)
    rows = []
    for ch in panel.columns:
        s = logv[ch]
        # I start at month 12 because the 12-month average and 'same move last year' need a full year of history.
        for i in range(12, len(months) - horizon):
            # same_month_last_year: how the value moved over the same horizon one year earlier
            rows.append({
                "month": months[i], "target_month": months[i + horizon], "chapter": ch,
                "log_level": s.iloc[i],
                "change_1m": s.iloc[i] - s.iloc[i - 1], "change_2m": s.iloc[i] - s.iloc[i - 2],
                "gap_to_3m_avg": s.iloc[i - 2:i + 1].mean() - s.iloc[i],
                # Positive = the category is below its usual level. This turned out to be the strongest signal (found after the test).
                "gap_to_12m_avg": s.iloc[i - 11:i + 1].mean() - s.iloc[i],
                "same_month_last_year": s.iloc[i - 12 + horizon] - s.iloc[i - 12],
                # Month as a point on a circle, so December and January sit next to each other.
                "month_sin": np.sin(2 * np.pi * int(months[i][5:]) / 12),
                "month_cos": np.cos(2 * np.pi * int(months[i][5:]) / 12),
                "value": panel[ch].iloc[i], "future_value": panel[ch].iloc[i + horizon],
                "rises": int(s.iloc[i + horizon] > s.iloc[i]),
            })
    return pd.DataFrame(rows)


def models() -> dict:
    # Numbers are put on one scale and the category becomes yes/no columns, because models need numbers, not names.
    prep = ColumnTransformer([("num", StandardScaler(), NUMERIC), ("chapter", OneHotEncoder(handle_unknown="ignore"), ["chapter"])])
    return {
        # C=0.5 keeps the weights modest, which suits a small dataset. class_weight='balanced' stops either model from
        # just predicting whichever outcome is more common.
        "Logistic regression": Pipeline([("prep", prep), ("m", LogisticRegression(C=0.5, class_weight="balanced", max_iter=5000))]),
        # 400 trees; every leaf must hold at least 5 rows so no tree memorises single months; random_state fixes the
        # randomness so I get the same result every run.
        "Random forest": Pipeline([("prep", prep), ("m", RandomForestClassifier(
            n_estimators=400, min_samples_leaf=5, max_features="sqrt", class_weight="balanced", random_state=42))]),
    }


def walk_forward(rows: pd.DataFrame, start: str, end: str, horizon: int) -> pd.DataFrame:
    """Score every method for each month t in the window (target = t + horizon), training only on what was known at t."""
    out = []
    for month in sorted(rows.month.unique()):
        target = rows.loc[rows.month == month, "target_month"].iloc[0]
        if not (start <= target <= end):
            continue
        now = rows[rows.month == month]
        # The key line against leakage: I only train on rows whose outcome was already known at this month.
        known = rows[rows.target_month <= month]  # outcomes already observed at time t
        preds = now[["month", "target_month", "chapter", "value", "future_value", "rises"]].copy()
        for name, col in RULES.items():
            preds[name] = now[col].to_numpy()
        for name, model in models().items():
            # A fresh copy of the model, retrained from scratch every month (walk-forward).
            fit = clone(model).fit(known[["chapter", *NUMERIC]], known["rises"])
            preds[name] = fit.predict_proba(now[["chapter", *NUMERIC]])[:, 1]
        out.append(preds)
    return pd.concat(out, ignore_index=True)


def auc_ci(p: pd.DataFrame, method: str, rng: np.random.Generator, other: str | None = None) -> dict:
    """Pooled ROC AUC, with a 95% interval from resampling whole months; optionally the paired difference vs `other`."""
    months = p.target_month.unique()
    groups = {m: p[p.target_month == m] for m in months}
    point = roc_auc_score(p.rises, p[method])
    diff = roc_auc_score(p.rises, p[method]) - roc_auc_score(p.rises, p[other]) if other else None
    boots, dboots = [], []
    for _ in range(N_BOOT):
        # I resample whole months, not single predictions: the 15 categories in one month share the same economy, so
        # treating them as independent would make the interval look narrower than it really is.
        b = pd.concat([groups[m] for m in rng.choice(months, len(months))])
        if b.rises.nunique() < 2:
            continue
        a = roc_auc_score(b.rises, b[method]); boots.append(a)
        if other:
            dboots.append(a - roc_auc_score(b.rises, b[other]))
    res = {"auc": round(point, 3), "low": round(float(np.percentile(boots, 2.5)), 3), "high": round(float(np.percentile(boots, 97.5)), 3)}
    if other:
        res.update({"diff_vs": other, "diff": round(diff, 3), "diff_low": round(float(np.percentile(dboots, 2.5)), 3),
                    "diff_high": round(float(np.percentile(dboots, 97.5)), 3)})
    return res


def classify(p: pd.DataFrame, method: str) -> pd.Series:
    """Flag a rise: probability >= 0.5 for models; for rules, a positive signal."""
    return (p[method] > 0).astype(int) if method in RULES else (p[method] >= 0.5).astype(int)


def evaluate(panel: pd.DataFrame, horizon: int, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    rows = build_rows(panel, horizon)
    methods = [*RULES, *models()]
    sel = walk_forward(rows, *SELECTION, horizon)
    test = walk_forward(rows, *TEST, horizon)
    selection = {m: round(roc_auc_score(sel.rises, sel[m]), 3) for m in methods}
    # The method is chosen here, from the selection period only. The test results below never change this choice.
    chosen = max(selection, key=selection.get)
    best_rule = max(RULES, key=lambda r: selection[r])
    results = {}
    for m in methods:
        r = auc_ci(test, m, rng, other=best_rule if m == chosen and m != best_rule else None)
        flag = classify(test, m)
        tp = int(((flag == 1) & (test.rises == 1)).sum()); fp = int(((flag == 1) & (test.rises == 0)).sum())
        fn = int(((flag == 0) & (test.rises == 1)).sum()); tn = int(((flag == 0) & (test.rises == 0)).sum())
        by_month = [round(roc_auc_score(g.rises, g[m]), 3) if g.rises.nunique() == 2 else None
                    for _, g in test.groupby("target_month")]
        results[m] = {**r, "selection_auc": selection[m], "tp": tp, "fp": fp, "fn": fn, "tn": tn, "by_month": by_month}
    return {"horizon": horizon, "chosen": chosen, "best_rule": best_rule, "rows": len(rows),
            "train_rows_first_test": int((rows.target_month <= sorted(test.month.unique())[0]).sum()),
            "rise_share": round(float(test.rises.mean()), 3), "test_predictions": len(test),
            "test_months": sorted(test.target_month.unique()), "methods": results, "predictions": test}


def main() -> None:
    panel = load_panel()
    one, three = evaluate(panel, 1), evaluate(panel, 3)
    total = pd.read_csv(HERE / "data" / "monthly_imports_2023_2026.csv", dtype={"chapter": str})
    total = total[total.chapter == "Total"].set_index("month")["imports_million_pula"]
    revisions = pd.read_csv(HERE / "data" / "revisions.csv").to_dict("records")

    methods = list(one["methods"])

    def by_month(res: dict) -> dict:
        return {m: [{"chapter": r["chapter"], "rises": int(r["rises"]), "value": float(r["value"]),
                     "future_value": float(r["future_value"]), **{k: round(float(r[k]), 3) for k in methods},
                     # the flag is exported, not recomputed from rounded scores (0.4996 would round to 0.500)
                     "flags": {k: int(r[k] > 0 if k in RULES else r[k] >= 0.5) for k in methods}}
                    for r in g.to_dict("records")]
                for m, g in res.pop("predictions").groupby("target_month")}

    predictions = {"1": by_month(one), "3": by_month(three)}
    # diagnostic found after the test by inspecting the model, reported as such: one feature on its own
    # I report this as a lead, not a tested claim, because I only looked for it after seeing the test.
    signal = {}
    for h in (1, 3):
        rows = build_rows(panel, h)
        t = rows[(rows.target_month >= TEST[0]) & (rows.target_month <= TEST[1])]
        signal[str(h)] = round(roc_auc_score(t.rises, t["gap_to_12m_avg"]), 3)
    last = panel.iloc[-1]
    data = {
        "source": "Statistics Botswana, Botswana Food & Beverages Imports reports (Dec 2024, Dec 2025, Aug 2026), Table 3",
        "months": list(panel.index), "total": [round(v, 1) for v in total.loc[panel.index]],
        "chapters": [{"code": c, "name": CHAPTER_NAMES[c], "values": [round(v, 1) for v in panel[c]]}
                     for c in last.sort_values(ascending=False).index],
        "headline": HEADLINE, "revisions": revisions,
        "design": {"selection": SELECTION, "test": TEST, "bootstrap": N_BOOT},
        "one_month": one, "three_month": three, "predictions": predictions, "signal_12m_auc": signal,
    }
    (HERE / "data.json").write_text(json.dumps(data, separators=(",", ":")))

    for res in (one, three):
        print(f"\nHorizon {res['horizon']} month(s): {res['rows']} rows; test {res['test_predictions']} predictions, "
              f"{res['rise_share']:.0%} rises; chosen on selection period: {res['chosen']} (best rule: {res['best_rule']})")
        for m, r in res["methods"].items():
            extra = f"  diff vs {r['diff_vs']}: {r['diff']:+.3f} [{r['diff_low']:+.3f}, {r['diff_high']:+.3f}]" if "diff" in r else ""
            print(f"  {m:28s} selection {r['selection_auc']:.3f} | test AUC {r['auc']:.3f} [{r['low']:.3f}, {r['high']:.3f}] "
                  f"| caught {r['tp']}/{r['tp'] + r['fn']}, false alarms {r['fp']}{extra}")


if __name__ == "__main__":
    main()
