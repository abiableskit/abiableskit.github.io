"""Botswana food and beverage imports: can recent history tell which import chapters will rise next month?

Data: Statistics Botswana, "Botswana Food & Beverage Imports, August 2026", Table 3 (page 4): monthly import values
in million pula for 16 HS chapters plus "Other", January 2025 to August 2026 (data/monthly_imports_by_chapter.csv).

Target: 1 if a chapter's import value rises next month, 0 if it is flat or falls.
Validation: expanding window grouped by target month (March to July 2026), then August 2026 as a final holdout.
Models are compared with a rule of thumb that needs no training ("what fell last month tends to bounce back").

    python analysis.py      # prints the results and writes data.json for the web page
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

HERE = Path(__file__).resolve().parent

# HS chapter names (Harmonized System nomenclature), shortened for charts
CHAPTER_NAMES = {
    "02": "Meat", "04": "Dairy, eggs and honey", "07": "Vegetables", "08": "Fruit and nuts",
    "09": "Coffee, tea and spices", "10": "Cereals", "11": "Milled grain products", "15": "Fats and oils",
    "16": "Meat and fish preparations", "17": "Sugar and confectionery", "18": "Cocoa products",
    "19": "Cereal and bakery products", "20": "Vegetable and fruit preparations", "21": "Other food preparations",
    "22": "Beverages", "23": "Animal feed and food residues", "Other": "Other food and beverages",
}
HEADLINE = {"month": "2026-08", "food_imports_m": 1190.1, "total_imports_m": 8214.5}  # Table 1, page 1

FEATURES = ["chapter", "current_import", "previous_import", "two_months_ago_import", "change_prev_month",
            "pct_change_prev_month", "rolling_mean_3m", "month_sin", "month_cos"]


def load_panel() -> pd.DataFrame:
    df = pd.read_csv(HERE / "data" / "monthly_imports_by_chapter.csv", dtype={"chapter": str}, parse_dates=["month"])
    df["chapter"] = df["chapter"].str.zfill(2).where(df["chapter"] != "Other", "Other")
    order = list(dict.fromkeys(df["chapter"]))  # keep the publication's order: random forest results depend on row order
    return df.pivot(index="month", columns="chapter", values="imports_million_pula").sort_index()[order]


def build_features(panel: pd.DataFrame) -> pd.DataFrame:
    """One row per chapter and month: what was known that month, and whether imports rose the next month."""
    months = panel.index
    rows = []
    for ch in panel.columns:
        s = panel[ch]
        for i in range(2, len(months) - 1):
            cur, prev, prev2 = s.iloc[i], s.iloc[i - 1], s.iloc[i - 2]
            rows.append({
                "feature_month": months[i], "target_month": months[i + 1], "chapter": ch,
                "current_import": cur, "previous_import": prev, "two_months_ago_import": prev2,
                "change_prev_month": cur - prev, "pct_change_prev_month": (cur - prev) / prev if prev else 0.0,
                "rolling_mean_3m": s.iloc[i - 2:i + 1].mean(),
                "month_sin": np.sin(2 * np.pi * months[i].month / 12), "month_cos": np.cos(2 * np.pi * months[i].month / 12),
                "target_increase": int(s.iloc[i + 1] > cur), "next_import": s.iloc[i + 1],
            })
    return pd.DataFrame(rows)


def models() -> dict:
    prep = ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), FEATURES[1:]),
        ("chapter", OneHotEncoder(handle_unknown="ignore"), ["chapter"]),
    ])
    return {
        "Logistic regression": Pipeline([("prep", prep), ("model", LogisticRegression(
            class_weight="balanced", max_iter=2000, random_state=42))]),
        "Random forest": Pipeline([("prep", prep), ("model", RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, class_weight="balanced", max_features="sqrt", random_state=42))]),
    }


def rule_of_thumb(df: pd.DataFrame) -> np.ndarray:
    """No training: the further a chapter is below its 3-month average, the more likely it rises next month."""
    return (df["rolling_mean_3m"] - df["current_import"]) / df["rolling_mean_3m"]


def evaluate(df: pd.DataFrame) -> dict:
    target_months = sorted(df["target_month"].unique())
    holdout, cv_months = target_months[-1], target_months[-6:-1]
    out = {}
    for name in ["Rule of thumb (no model)", *models()]:
        fold_auc = []
        for m in cv_months:
            tr, va = df[df.target_month < m], df[df.target_month == m]
            p = rule_of_thumb(va) if name.startswith("Rule") else clone(models()[name]).fit(
                tr[FEATURES], tr.target_increase).predict_proba(va[FEATURES])[:, 1]
            fold_auc.append(roc_auc_score(va.target_increase, p))
        tr, te = df[df.target_month < holdout], df[df.target_month == holdout]
        if name.startswith("Rule"):
            score = rule_of_thumb(te).to_numpy()
            pred = (score > 0).astype(int)
        else:
            score = clone(models()[name]).fit(tr[FEATURES], tr.target_increase).predict_proba(te[FEATURES])[:, 1]
            pred = (score >= 0.5).astype(int)
        y = te.target_increase.to_numpy()
        out[name] = {
            "fold_auc": [round(a, 3) for a in fold_auc],
            "cv_auc": round(float(np.mean(fold_auc)), 3), "cv_auc_sd": round(float(np.std(fold_auc, ddof=1)), 3),
            "holdout_auc": round(roc_auc_score(y, score), 3), "accuracy": round(accuracy_score(y, pred), 3),
            "precision": round(precision_score(y, pred, zero_division=0), 3), "recall": round(recall_score(y, pred, zero_division=0), 3),
            "f1": round(f1_score(y, pred, zero_division=0), 3), "confusion": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
            "holdout": [{"chapter": c, "score": round(float(s), 3), "predicted": int(p_), "actual": int(a)}
                        for c, s, p_, a in zip(te.chapter, score, pred, y)],
        }
    out["cv_months"] = [pd.Timestamp(m).strftime("%Y-%m") for m in cv_months]
    out["holdout_month"] = pd.Timestamp(holdout).strftime("%Y-%m")
    return out


def main() -> None:
    panel = load_panel()
    df = build_features(panel)
    results = evaluate(df)
    aug = panel.iloc[-1]
    data = {
        "source": "Statistics Botswana, Botswana Food & Beverage Imports, August 2026, Table 3",
        "months": [m.strftime("%Y-%m") for m in panel.index],
        "chapters": [{"code": c, "name": CHAPTER_NAMES[c], "values": [round(v, 1) for v in panel[c]]}
                     for c in aug.sort_values(ascending=False).index],
        "headline": HEADLINE,
        "rows": len(df), "positive_share": round(float(df.target_increase.mean()), 3),
        "results": results,
    }
    (HERE / "data.json").write_text(json.dumps(data, separators=(",", ":")))
    for name, r in results.items():
        if isinstance(r, dict):
            print(f"{name:26s} CV AUC {r['cv_auc']:.3f} (SD {r['cv_auc_sd']:.3f}) folds {r['fold_auc']}  "
                  f"Aug AUC {r['holdout_auc']:.3f} acc {r['accuracy']:.3f} prec {r['precision']:.3f} rec {r['recall']:.3f} CM {r['confusion']}")
    print(f"{len(df)} rows, {data['positive_share']:.1%} increases; August chapter sum {aug.sum():.1f} vs headline {HEADLINE['food_imports_m']}")


if __name__ == "__main__":
    main()
