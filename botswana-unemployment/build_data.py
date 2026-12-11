"""Botswana unemployment: the trend, who it hits, and why the published numbers differ.

Two kinds of real, public data:

  * ILO modelled estimates (World Bank WDI API): total, youth (15-24), women and men, 2005-2025. One consistent
    definition every year, so the trend is comparable, and comparable with other countries.
  * Statistics Botswana survey results, typed in from the agency's own publications (links in OFFICIAL below). These
    are the national figures, with Botswana's own definitions (youth = 15-35), and they differ in level.

`python build_data.py --refresh` downloads the World Bank series again (needs internet); without it the stored snapshot
in data/worldbank_snapshot.json is used, so the page can be rebuilt offline. Standard library only.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

import phase2

HERE = Path(__file__).parent
SNAPSHOT = HERE / "data" / "worldbank_snapshot.json"
FIRST, LAST = 2005, 2025

# Statistics Botswana figures, each with the page it comes from. Typed in by hand; check against the source.
OFFICIAL = [
    {"survey": "Botswana Multi-Topic Household Survey 2015/16", "measure": "Unemployment rate", "value": 17.6,
     "source": "https://statsbots.org.bw/sites/default/files/documents/Botswana%20Multi-Topic%20Household%20Survey%202024_25.pdf"},
    {"survey": "Botswana Multi-Topic Household Survey 2024/25", "measure": "Unemployment rate", "value": 21.0,
     "source": "https://statsbots.org.bw/sites/default/files/documents/Botswana%20Multi-Topic%20Household%20Survey%202024_25.pdf"},
    {"survey": "Botswana Multi-Topic Household Survey 2015/16", "measure": "Youth unemployment rate (ages 15-35)", "value": 25.1,
     "source": "https://statsbots.org.bw/sites/default/files/documents/Botswana%20Multi-Topic%20Household%20Survey%202024_25.pdf"},
    {"survey": "Botswana Multi-Topic Household Survey 2024/25", "measure": "Youth unemployment rate (ages 15-35)", "value": 28.9,
     "source": "https://statsbots.org.bw/sites/default/files/documents/Botswana%20Multi-Topic%20Household%20Survey%202024_25.pdf"},
    {"survey": "Botswana Multi-Topic Household Survey 2024/25", "measure": "Young women unemployed (15-35)", "value": 30.7,
     "source": "https://statsbots.org.bw/sites/default/files/documents/Botswana%20Multi-Topic%20Household%20Survey%202024_25.pdf"},
    {"survey": "Botswana Multi-Topic Household Survey 2024/25", "measure": "Young men unemployed (15-35)", "value": 27.2,
     "source": "https://statsbots.org.bw/sites/default/files/documents/Botswana%20Multi-Topic%20Household%20Survey%202024_25.pdf"},
    {"survey": "Quarterly Multi-Topic Survey, Q1 2024", "measure": "Unemployment rate", "value": 27.6,
     "source": "https://www.statsbots.org.bw/latest-release?page=7"},
]

CODES = {"total": "SL.UEM.TOTL.ZS", "youth": "SL.UEM.1524.ZS", "female": "SL.UEM.TOTL.FE.ZS", "male": "SL.UEM.TOTL.MA.ZS"}


def refresh() -> None:
    """Download the four series from the World Bank API and rewrite the snapshot."""
    snap = json.loads(SNAPSHOT.read_text())
    for code in CODES.values():
        url = f"https://api.worldbank.org/v2/country/BWA/indicator/{code}?format=json&per_page=60&date={FIRST}:{LAST}"
        with urllib.request.urlopen(url, timeout=30) as r:
            meta, rows = json.load(r)
        snap["indicators"][code]["values"] = {row["date"]: row["value"] for row in rows if row["value"] is not None}
        snap["last_updated_by_source"] = meta.get("lastupdated", snap["last_updated_by_source"])
    snap["retrieved"] = date.today().isoformat()
    SNAPSHOT.write_text(json.dumps(snap, indent=1))


def load() -> tuple[dict, dict]:
    snap = json.loads(SNAPSHOT.read_text())
    years = list(range(FIRST, LAST + 1))
    series = {k: [snap["indicators"][c]["values"].get(str(y)) for y in years] for k, c in CODES.items()}
    return snap, {"years": years, **series}


def build(snap: dict, s: dict) -> dict:
    y = s["years"]
    at = lambda key, year: s[key][y.index(year)]
    return {
        "source": {k: snap[k] for k in ("source", "retrieved", "last_updated_by_source")},
        "urls": {k: snap["indicators"][c]["url"] for k, c in CODES.items()},
        "series": s, "official": OFFICIAL, "phase2": phase2.build(),
        "figures": {
            "latest_year": LAST, "total_latest": at("total", LAST), "youth_latest": at("youth", LAST),
            "female_latest": at("female", LAST), "male_latest": at("male", LAST),
            "total_2019": at("total", 2019), "youth_2019": at("youth", 2019),
            "total_change_since_2019": round(at("total", LAST) - at("total", 2019), 1),
            "youth_change_since_2019": round(at("youth", LAST) - at("youth", 2019), 1),
            "youth_jump_2019_2020": round(at("youth", 2020) - at("youth", 2019), 1),
            "gender_gap_latest": round(at("female", LAST) - at("male", LAST), 1),
            "youth_ratio_latest": round(at("youth", LAST) / at("total", LAST), 1),
            "total_low": min(v for v in s["total"] if v is not None),
            "total_low_year": y[s["total"].index(min(v for v in s["total"] if v is not None))],
            "bmths_change": round(OFFICIAL[1]["value"] - OFFICIAL[0]["value"], 1),
        },
    }


def main() -> None:
    if "--refresh" in sys.argv:
        refresh()
    snap, s = load()
    data = build(snap, s)
    (HERE / "data.json").write_text(json.dumps(data, indent=1))
    print(json.dumps(data["figures"], indent=1))


if __name__ == "__main__":
    main()
