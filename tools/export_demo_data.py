"""Export the data behind the interactive demos on the portfolio site.

Every number in assets/demo-data.json is computed from the projects' own data and code,
so the demos show real results, not illustrations. Run from the portfolio folder, with the
sibling project repos built (`python -m pipeline.run all` in lesedi-copper-intelligence):

    python tools/export_demo_data.py
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

SITE = Path(__file__).resolve().parents[1]
ROOT = SITE.parent
LESEDI = ROOT / "lesedi-copper-intelligence"
CUSTOMER = ROOT / "customer-insights-analysis"


def maintenance(con) -> dict:
    """Breakdowns caught and alert accuracy for each daily inspection budget (held-out 6 months)."""
    from analytics import maintenance as m

    feats = con.execute("select * from mining.feat_truck_health_daily").df()
    train, test = m.time_split(feats)
    chosen = m.cv_summary(m.time_series_cv(train)).index[0]
    results = m.train_models(train, test)
    baseline = "Logistic regression (baseline)"
    rows = []
    for per_day in range(1, 9):
        pick = m.breakdowns_caught(test, m.daily_alerts(test, results[chosen].scores, per_day))
        base = m.breakdowns_caught(test, m.daily_alerts(test, results[baseline].scores, per_day))
        rows.append({
            "per_day": per_day,
            "caught": pick["caught"],
            "catch_rate": round(pick["catch_rate"], 4),
            "precision": round(pick["alert_precision"], 4),
            "alerts": pick["alerts"],
            "baseline_catch_rate": round(base["catch_rate"], 4),
        })
    test_days = pd.to_datetime(test["date"]).dt.normalize().nunique()
    return {"model": chosen, "breakdowns": pick["breakdowns"], "test_days": int(test_days),
            "trucks": int(feats["truck_id"].nunique()), "budgets": rows}


def basket(con) -> dict:
    """Association rules between spare parts in breakdown repairs (the same baskets as the dbt mart)."""
    rules = con.execute("""
        select r.antecedent, r.consequent, r.baskets_with_both, r.confidence, r.lift
        from maintenance.mart_part_associations r
        where r.lift >= 1.5 and r.baskets_with_both >= 5
        order by r.antecedent, r.confidence desc
    """).df()
    catalog = con.execute("select part_no, description, lead_time_days from raw.parts_catalog").df()
    usage = con.execute("""
        select part_no, count(distinct wo_id) as jobs
        from staging.stg_work_order_parts where wo_type = 'breakdown' group by 1
    """).df()
    jobs = int(con.execute(
        "select count(distinct wo_id) from staging.stg_work_order_parts where wo_type = 'breakdown'").fetchone()[0])
    parts = catalog.merge(usage, on="part_no", how="left").fillna({"jobs": 0})
    keep = set(rules["antecedent"]) | set(rules["consequent"])
    parts = parts[parts["part_no"].isin(keep)].sort_values("description")
    return {
        "jobs": jobs,
        "parts": [{"id": r.part_no, "name": r.description, "lead_days": int(r.lead_time_days), "jobs": int(r.jobs)}
                  for r in parts.itertuples()],
        "rules": [{"from": r.antecedent, "to": r.consequent, "both": int(r.baskets_with_both),
                   "confidence": round(r.confidence, 4), "lift": round(r.lift, 2)} for r in rules.itertuples()],
    }


def ab_test() -> dict:
    """The A/B test re-run as it would have looked each day: when would we have known?"""
    from analysis import stats

    s = pd.read_csv(CUSTOMER / "data" / "ab_test_sessions.csv", parse_dates=["session_date"])
    days = []
    for d in sorted(s["session_date"].unique()):
        seen = s[s["session_date"] <= d]
        g = seen.groupby("variant")["converted"].agg(["sum", "count"])
        r = stats.two_proportion_ztest(int(g.loc["control", "sum"]), int(g.loc["control", "count"]),
                                       int(g.loc["treatment", "sum"]), int(g.loc["treatment", "count"]))
        days.append({
            "date": pd.Timestamp(d).strftime("%Y-%m-%d"),
            "n_control": int(g.loc["control", "count"]), "n_treatment": int(g.loc["treatment", "count"]),
            "control": round(r.control, 5), "treatment": round(r.treatment, 5),
            "lift": round(r.relative_lift, 4),
            "lift_low": round(r.ci_low / r.control, 4), "lift_high": round(r.ci_high / r.control, 4),
            "p": float(f"{r.p_value:.3g}"),
        })
    needed = stats.sample_size_per_group(days[-1]["control"], 0.15)
    return {"days": days, "needed_per_group": int(needed)}


def main() -> None:
    sys.path[:0] = [str(LESEDI), str(CUSTOMER)]
    con = duckdb.connect(str(LESEDI / "data" / "warehouse.duckdb"), read_only=True)
    data = {
        "generated": date.today().isoformat(),
        "maintenance": maintenance(con),
        "basket": basket(con),
        "ab_test": ab_test(),
    }
    out = SITE / "assets" / "demo-data.json"
    out.write_text(json.dumps(data, separators=(",", ":")))
    print(f"wrote {out.relative_to(SITE)} ({out.stat().st_size / 1024:.1f} KB)")
    print(json.dumps(data["maintenance"], indent=1)[:900])


if __name__ == "__main__":
    main()
