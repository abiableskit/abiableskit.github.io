# Loan book in Power BI: build guide

The same fictional microlender as the web dashboard (`../loan-book/`), rebuilt as a Power BI report. Everything you need is in
this folder; the report itself (`loan-book.pbix`) has to be built in Power BI Desktop, which runs only on Windows.

| File | What it is |
|---|---|
| `data/fact_loan_month.csv` | one row per loan per month it was open (16,419 rows): due, paid, missed instalments, balance, written off |
| `data/dim_loan.csv` | one row per loan (2,831): product, month issued, amount, term, instalment, status, first instalment missed |
| `data/dim_date.csv` | one row per month, January 2025 to December 2026 |
| `measures.dax` | every DAX measure, ready to paste |
| `theme.json` | the portfolio's colours as a Power BI theme |

Rebuild the CSVs at any time with `python ../loan-book/export_powerbi.py` (same seed as the web page).

## 0. Get Power BI Desktop (Windows)

Power BI Desktop has no Mac version. Options, cheapest first:
- a Windows PC (work, a friend's, a library or university lab);
- Windows 11 in a virtual machine on your Mac (Parallels or VMware Fusion);
- a cloud Windows desktop.

Install Power BI Desktop free from the Microsoft Store. A free account is enough to build and save the report.

## 1. Load the data (10 minutes)

1. **Home > Get data > Text/CSV**, load `fact_loan_month.csv`, `dim_loan.csv` and `dim_date.csv`.
2. In **Transform data**, set types: every `month` and `issued_month` column to **Date**; amounts, balances, due, paid and
   written_off to **Fixed decimal number**; `missed_instalments`, `term_months` and `missed_first_instalment` to **Whole number**.
   Close & Apply.
3. **Model view**, relationships:
   - `dim_loan[loan_id]` 1 → * `fact_loan_month[loan_id]` (active)
   - `dim_date[month]` 1 → * `fact_loan_month[month]` (active)
   - `dim_date[month]` 1 → * `dim_loan[issued_month]` (**inactive**: the measures switch it on with `USERELATIONSHIP`)
4. Select `dim_date`, **Table tools > Mark as date table**, column `month`.
5. **View > Themes > Browse for themes**, pick `theme.json`.

This is a **star schema**: one fact table of events, surrounded by dimension tables you filter by.

## 2. Add the measures (10 minutes)

Open `measures.dax`. Add the calculated column first (Modeling > New column, on `fact_loan_month`), then each measure
(Modeling > New measure). Format `PAR30 %`, `Collection Rate %`, `First Instalment Miss %` and `Share 2+ Behind %` as
percentages with one decimal, and the money measures as whole numbers with a thousands separator.

## 3. Build three pages (30 to 60 minutes)

**Page 1: Overview**
- Slicer: `dim_loan[product]`.
- Cards: `Outstanding Balance`, `PAR30 %`, `Collection Rate %`, `Written Off`.
- Line chart: x `dim_date[month]`, y `PAR30 %`, legend `dim_loan[product]`.
- Title: "Cash loans carry the risk: 14.7% at risk against 1.5% for payroll loans".

**Page 2: Early warning**
- Column chart: x `dim_date[month]`, y `First Instalment Miss %`, with a filter `dim_loan[product] = Cash`.
- Add a constant line (Analytics pane) at the alarm threshold, 11.2%.
- Title: "Relaxed checks show up in first instalments a month before PAR30".

**Page 3: Vintages**
- Matrix: rows `dim_loan[issued_month]`, columns `fact_loan_month[Months on Book]` (filter it to 1 to 6), values
  `Share 2+ Behind %`. Turn on conditional formatting (background colour scale) so bad vintages stand out.
- Title: "Loans issued from March 2026 go bad faster".

Keep titles as findings, not labels: a reader should get the point without reading the chart.

## 4. Check the numbers match the dashboard

| Check | Expected |
|---|---|
| Loans issued, whole period | 2,831 (P15,574,500) |
| `PAR30 %`, December 2026, all products | 3.4% |
| `PAR30 %`, December 2026, Cash / Payroll | 14.7% / 1.5% |
| `Collection Rate %`, 2026 | 86.8% |
| `Written Off`, whole period | P214,800 |
| `First Instalment Miss %`, Cash, Feb / Mar / Apr 2026 issues | 3.8% / 16.7% / 14.0% |

If one doesn't match, the usual cause is a missing relationship or a column loaded as text.

## 5. Put it in the portfolio

1. Save as `loan-book.pbix` in this folder.
2. Export each page as an image (**File > Export > Export to PDF**, then screenshot each page, or use a screenshot tool), and
   save them here as `overview.png`, `early-warning.png` and `vintages.png`.
3. Send them to me (or commit them), and I'll add a "Also built in Power BI" section to the loan book page and the home page.

**Publish to web** (a public link to the interactive report) needs a work or school Microsoft account and an administrator who
allows it. Screenshots plus the `.pbix` on GitHub are enough for a portfolio.

## What to say in an interview

"I built the same loan book twice: as a web dashboard and in Power BI. In Power BI it's a star schema with a fact table of
loan-months and dimensions for loans and dates. PAR30 is a month-end snapshot measure, collections are flows over the period,
and first-instalment misses use an inactive relationship on the issue date with USERELATIONSHIP. I checked every number
against the original."
