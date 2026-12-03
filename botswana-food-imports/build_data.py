"""Build the monthly food-imports panel (January 2023 to August 2026) from Statistics Botswana's own reports.

Statistics Botswana only publishes these numbers as PDFs, so I wrote this script to read them out.

Each monthly "Botswana Food & Beverages Imports" report has a Table 3 with about 20-24 months of values by HS chapter.
Three reports together cover January 2023 to August 2026; for every month the most recent report is used, because
later reports carry revised figures. A fourth report (August 2024) is read only to measure revisions.

Checks I added (the script stops if one fails), so a parsing mistake can never reach the analysis:
  * every month's chapters add up to the published total (within P0.5m of rounding);
  * every month from January 2023 to August 2026 is present exactly once;
  * the months the original 20-month study used match this build exactly.

The reports list a different set of chapters each year (smaller chapters move in and out of "Other"), so the panel keeps
the 14 chapters that every report lists, plus "Rest" = published total - those 14 chapters. "Rest" therefore means the
same thing in every month.

    python build_data.py      # downloads the four PDFs into pdf/ (not committed), writes data/*.csv
"""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

import pandas as pd
import pypdf

HERE = Path(__file__).resolve().parent
PDF_DIR, DATA_DIR = HERE / "pdf", HERE / "data"
BASE = "https://www.statsbots.org.bw/sites/default/files/publications/"
REPORTS = {  # vintage -> file name on statsbots.org.bw
    "2024-08": "Botswana%20Food%20%26%20Beverages%20Imports%20August%202024.pdf",
    "2024-12": "Botswana%20Food%20and%20Beverages%20Imports%20December%20%202024.pdf",
    "2025-12": "Botswana%20Food%20and%20Beverage%20Imports%20December%202025.pdf",
    "2026-08": "Botswana%20Food%20and%20Beverages%20Imports%20August%202026.pdf",
}
USE = {"2024-12": ("2023-01", "2023-12"), "2025-12": ("2024-01", "2024-12"), "2026-08": ("2025-01", "2026-08")}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
# The site refuses requests with no browser name, so I send a polite, honest one.
UA = "Mozilla/5.0 (compatible; portfolio-data-build)"


def download(vintage: str) -> Path:
    PDF_DIR.mkdir(exist_ok=True)
    path = PDF_DIR / f"food_imports_{vintage}.pdf"
    if not path.exists():
        req = urllib.request.Request(BASE + REPORTS[vintage], headers={"User-Agent": UA})
        data = urllib.request.urlopen(req, timeout=120).read()
        # Every PDF starts with %PDF. If the site sends an error page instead, I want to know now, not when parsing fails.
        if not data.startswith(b"%PDF"):
            raise RuntimeError(f"{vintage}: the download is not a PDF")
        path.write_bytes(data)
    return path


def parse_table3(path: Path) -> pd.DataFrame:
    """Rows of Table 3 as a month x chapter table (columns include 'Other' and 'Total')."""
    text = "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(path).pages)
    # I only need Table 3 (values by HS chapter), so I skip everything before it.
    body = text[text.index("Table 3"):]
    # The header row tells me which chapters this report lists; it changes from year to year.
    header = re.search(r"Period\s*\\?\s*HS\s+([0-9 ]+Other\s+Total)", body)
    cols = [c.zfill(2) if c.isdigit() else c for c in header.group(1).split()]
    year, records = None, {}
    for line in body[header.end():].splitlines():
        line = line.strip()
        if "Contribution" in line or "Annex" in line:
            break  # the share-of-total block and the annex follow the values
        # A month row looks like 'Jan 2025 12.3 45.6 ...'; the year is only written on the first month of each year.
        m = re.match(r"^([A-Za-z]{3})[_ ]?(\d{4})?\s+(.*)$", line)
        if not m or m.group(1).lower() not in MONTHS:
            continue  # quarter and annual total rows
        year = int(m.group(2)) if m.group(2) else year
        values = [float(v.replace(",", "")) for v in re.findall(r"[\d,]+\.\d", m.group(3))]
        # If a row has the wrong number of values, the PDF text was read wrongly. I stop rather than guess.
        if len(values) != len(cols):
            raise ValueError(f"{path.name}: {line[:40]}... has {len(values)} values for {len(cols)} columns")
        month = f"{year}-{MONTHS[m.group(1).lower()]:02d}"
        if month in records:
            raise ValueError(f"{path.name}: {month} appears twice")
        records[month] = values
    return pd.DataFrame.from_dict(records, orient="index", columns=cols).sort_index()


def main() -> None:
    tables = {v: parse_table3(download(v)) for v in REPORTS}

    for v, t in tables.items():  # check 1: chapters add up to the published total
        gap = (t.drop(columns="Total").sum(axis=1) - t["Total"]).abs()
        assert gap.max() <= 0.5, f"{v}: chapters do not add up to the total in {gap.idxmax()} (gap {gap.max():.1f})"

    # Only the chapters listed in every report, so each category means the same thing in every month.
    common = sorted(set.intersection(*(set(tables[v].columns) for v in USE)) - {"Other", "Total"})
    parts = []
    # For each month I use the newest report that covers it, because later reports carry corrected figures.
    for v, (start, end) in USE.items():
        t = tables[v].loc[start:end, common + ["Total"]].copy()
        # 'Rest' is everything else, worked out from the published total so the categories still add up.
        t["Rest"] = (t["Total"] - t[common].sum(axis=1)).round(1)
        t["source_report"] = f"Food & Beverages Imports, {pd.Timestamp(v).strftime('%B %Y')}"
        parts.append(t)
    panel = pd.concat(parts)

    expected = pd.period_range("2023-01", "2026-08", freq="M").strftime("%Y-%m")  # check 2: complete, no duplicates
    assert list(panel.index) == list(expected), "months missing or duplicated"

    original = pd.read_csv(DATA_DIR / "original_study_jan2025_aug2026.csv", dtype={"chapter": str})  # check 3
    original["month"] = original["month"].str[:7]
    o = original[original.chapter.isin(common)].pivot(index="month", columns="chapter", values="imports_million_pula")
    assert (o - panel.loc[o.index, o.columns]).abs().max().max() < 0.05, "does not match the original 20-month data"

    long = (panel.reset_index(names="month").melt(id_vars=["month", "source_report"], value_vars=common + ["Rest", "Total"],
                                                   var_name="chapter", value_name="imports_million_pula"))
    long.sort_values(["chapter", "month"]).to_csv(DATA_DIR / "monthly_imports_2023_2026.csv", index=False)

    # revisions: how much later reports changed figures already published
    # I measure how much later reports changed earlier months, to show revisions are too small to matter.
    rows = []
    for a, b in [("2024-08", "2024-12"), ("2024-12", "2025-12"), ("2025-12", "2026-08")]:
        both = tables[a].index.intersection(tables[b].index)
        change = (tables[b].loc[both, "Total"] / tables[a].loc[both, "Total"] - 1).abs() * 100
        rows.append({"earlier_report": a, "later_report": b, "months_compared": len(both),
                     "mean_abs_revision_pct": round(change.mean(), 2), "max_abs_revision_pct": round(change.max(), 2)})
    pd.DataFrame(rows).to_csv(DATA_DIR / "revisions.csv", index=False)
    print(f"{len(panel)} months x {len(common)} chapters + Rest; revisions:\n{pd.DataFrame(rows).to_string(index=False)}")


if __name__ == "__main__":
    main()
