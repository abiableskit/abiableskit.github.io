"""Export the loan book as a star schema for Power BI: one fact table and two dimension tables.

Run:  python export_powerbi.py      (writes ../powerbi-loan-book/data/*.csv)

  fact_loan_month   one row per loan per month it was open: due, paid, instalments missed, balance, written off
  dim_loan          one row per loan: product, month issued, amount, term, instalment, final status, first instalment missed
  dim_date          one row per month, with year, quarter and month name, marked as the date table in Power BI

Same simulation and seed as the web page, so every number in the report matches the dashboard.
"""
from __future__ import annotations

import csv
from pathlib import Path

import build_data as b

OUT = Path(__file__).parent.parent / "powerbi-loan-book" / "data"


def write(name: str, cols: list[str], rows: list[list]) -> None:
    with open(OUT / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    loans, events = b.simulate()
    write("fact_loan_month.csv", ["loan_id", "month", "due", "paid", "missed_instalments", "balance", "written_off"],
          [[e["loan"], e["month"] + "-01", e["due"], e["paid"], e["missed"], e["balance"], e["written_off"]]
           for e in events])
    write("dim_loan.csv", ["loan_id", "issued_month", "product", "amount", "term_months", "instalment", "status", "missed_first_instalment"],
          [[l["id"], l["issued"] + "-01", l["product"], l["amount"], l["term"], l["instalment"], l["status"],
            "" if l["missed_first"] is None else int(l["missed_first"])] for l in loans])
    months = b.MONTHS
    write("dim_date.csv", ["month", "year", "quarter", "month_number", "month_name"],
          [[m + "-01", int(m[:4]), f"Q{(int(m[5:]) - 1) // 3 + 1}", int(m[5:]),
            ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m[5:]) - 1]] for m in months])
    print(f"{len(events)} fact rows, {len(loans)} loans written to {OUT}")


if __name__ == "__main__":
    main()
