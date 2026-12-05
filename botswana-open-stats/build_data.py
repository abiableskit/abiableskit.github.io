"""Build data.json for the Botswana Open Stats page from the pipeline's published CPI outputs.

The numbers come from github.com/abiableskit/botswana-open-stats (`python -m bwstats cpi`), which
reads every monthly CPI release, checks it three ways and writes data/open/series/. This script only
reshapes those outputs for the page and computes the figures the text quotes, so nothing on the
page is typed in by hand.

    python build_data.py [path/to/botswana-open-stats/data/open/series]
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Projects/botswana-open-stats/data/open/series"
OUT = Path(__file__).with_name("data.json")
MEASURES = ["all_items", "non_tradeables", "domestic_tradeables", "imported_tradeables", "all_tradeables"]


def load():
    rows = list(csv.DictReader(open(SRC / "cpi_monthly.csv")))
    checks = json.loads((SRC / "cpi_checks.json").read_text())
    return rows, checks


MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
               "October", "November", "December"]


def long(ym: str) -> str:
    return f"{MONTH_NAMES[int(ym[5:]) - 1]} {ym[:4]}"


def caught(checks: dict) -> list[str]:
    """Plain-English list of what the checks found, written from the check report."""
    c = checks["checks"]
    out = []
    problems = c["arithmetic"].get("problems", [])
    # A wrong index breaks its own month and the month a year later: report it once, by its first month.
    seen = set()
    for g in problems:
        y, m = g["month"].split("-")
        if (f"{int(y) - 1}-{m}", g["measure"]) in seen:
            continue
        seen.add((g["month"], g["measure"]))
        corrected = [r for r in c["agreement_between_releases"]["examples"] if r["month"] == g["month"] and r["measure"] == g["measure"]]
        text = (f"A wrong {g['measure'].replace('_', ' ')} index for {long(g['month'])} was printed in {g['releases']} releases, "
                f"{long(g['first_release'])} to {long(g['last_release'])}: it contradicts the published inflation rate")
        if corrected:
            text += ". Later releases corrected it, and the series uses the corrected value"
        out.append(text)
    for m in c["pdf_vs_same_release_excel"]["mislinked"][:3]:
        out.append(f"The Excel link beside the {long(m['release'])} release opens the tables for {long(m['workbook_ends'])}")
    rev = c["agreement_between_releases"]
    out.append(f"Only {rev['revised']} of {rev['values_published_more_than_once']:,} restated values were ever revised between releases")
    if checks["not_parsed"]:
        out.append(f"{len(checks['not_parsed'])} releases ({', '.join(long(m) for m in checks['not_parsed'][:4])}) print the table as an "
                   "image, so it can't be read without OCR; every month they cover is restated in other releases")
    return out


def main() -> None:
    rows, checks = load()
    # One value per month and measure. Where a month was published on both index bases, the
    # December 2018 base (the current one) is used; inflation rates don't depend on the base.
    best: dict[tuple, dict] = {}
    for r in rows:
        key = (r["month"], r["measure"])
        if key not in best or r["base"] > best[key]["base"]:
            best[key] = r
    months = sorted({m for m, _ in best})
    series = {}
    for me in MEASURES:
        series[me] = {
            "inflation": [float(best[(m, me)]["inflation"]) if (m, me) in best and best[(m, me)]["inflation"] else None
                          for m in months],
            "index": [float(best[(m, me)]["index"]) if (m, me) in best and best[(m, me)]["base"] == "2018-12" else None
                      for m in months],
        }

    infl = series["all_items"]["inflation"]
    idx = series["all_items"]["index"]
    latest = len(months) - 1
    peak = max(range(len(months)), key=lambda i: infl[i] if infl[i] is not None else -1e9)
    low = min(range(len(months)), key=lambda i: infl[i] if infl[i] is not None else 1e9)
    # Largest one-month jump in the all-items index (Dec 2018 base only, so the base change isn't a jump).
    jumps = [(100 * (idx[i] / idx[i - 1] - 1), i) for i in range(1, len(months)) if idx[i] and idx[i - 1]]
    jump, jump_i = max(jumps)
    imp = series["imported_tradeables"]["inflation"]
    imp_peak = max((i for i in range(len(months)) if imp[i] is not None), key=lambda i: imp[i])

    c = checks["checks"]
    data = {
        "months": months,
        "series": series,
        "figures": {
            "latest_month": months[latest], "latest_inflation": infl[latest],
            "year_ago_inflation": infl[latest - 12],
            "peak_month": months[peak], "peak_inflation": infl[peak],
            "low_month": months[low], "low_inflation": infl[low],
            "jump_month": months[jump_i], "jump_pct": round(jump, 1),
            "jump_from": idx[jump_i - 1], "jump_to": idx[jump_i],
            "imported_peak_month": months[imp_peak], "imported_peak": imp[imp_peak],
            "imported_latest": imp[latest], "non_tradeables_latest": series["non_tradeables"]["inflation"][latest],
        },
        "pipeline": {
            "releases_found": checks["releases_found"], "releases_parsed": checks["releases_parsed"],
            "not_parsed": checks["not_parsed"], "observations": checks["observations"],
            "first_month": checks["first_month"], "last_month": checks["last_month"],
        },
        "checks": {
            "arithmetic": {k: c["arithmetic"][k] for k in ("checked", "failures", "distinct_problems")},
            "agreement": {k: c["agreement_between_releases"][k] for k in ("values_published_more_than_once", "revised")}
                         | {"examples": c["agreement_between_releases"]["examples"][:5]},
            "excel_same_release": {k: c["pdf_vs_same_release_excel"][k] for k in ("workbooks", "compared", "mismatches", "mislinked")},
            "excel_series": {k: (c["series_vs_newest_excel"] or {}).get(k) for k in ("compared", "mismatches", "workbook")},
        },
    }
    data["caught"] = caught(checks)
    OUT.write_text(json.dumps(data, separators=(",", ":")))
    shutil.copyfile(SRC / "cpi_monthly.csv", OUT.with_name("cpi_monthly.csv"))  # the page's download link
    try:
        card_image(data, OUT.parent.parent / "assets" / "open-stats.png")
    except ImportError:
        print("matplotlib not installed: card image not redrawn")
    print(f"wrote {OUT} ({len(months)} months, {months[0]} to {months[-1]})")
    print(json.dumps(data["figures"], indent=2))
    print(json.dumps(data["checks"], indent=2)[:3000])


def card_image(data: dict, path: Path) -> None:
    """The portfolio card's picture, in the same style as the other cards (1176 x 661)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    months, v = data["months"], data["series"]["all_items"]["inflation"]
    xs = range(len(months))
    navy, blue, muted, grid = "#0b2341", "#0063a6", "#667180", "#e6eaef"
    fig, ax = plt.subplots(figsize=(11.76, 6.61), dpi=100)
    fig.subplots_adjust(left=0.07, right=0.985, top=0.96, bottom=0.08)
    ax.fill_between(xs, v, 0, color=navy, alpha=0.06, linewidth=0)
    ax.plot(xs, v, color=navy, linewidth=3, solid_joinstyle="round")
    ax.plot([len(v) - 1], [v[-1]], "o", color=blue, markersize=13, markeredgecolor="white", markeredgewidth=2.5, zorder=5)
    i = max(xs, key=lambda k: v[k])
    ax.annotate(f"Peak {v[i]:.1f}%", (i, v[i]), xytext=(0, 14), textcoords="offset points", ha="center",
                fontsize=17, fontweight="bold", color=muted)
    ax.annotate(f"{v[-1]:.1f}%", (len(v) - 1, v[-1]), xytext=(-14, 12), textcoords="offset points", ha="right",
                fontsize=17, fontweight="bold", color=muted)
    ticks = [k for k, m in enumerate(months) if m.endswith("-01") and int(m[:4]) % 2 == 0]
    ax.set_xticks(ticks, [months[k][:4] for k in ticks])
    ax.set_ylim(min(0, min(v)) - 0.5, max(v) * 1.15)
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.0f}%")
    ax.grid(axis="y", color=grid, linewidth=1.2)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#8b96a5")
    ax.tick_params(colors=muted, labelsize=16, length=0, pad=8)
    ax.set_xlim(-1, len(v))
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    main()
