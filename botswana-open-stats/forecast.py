"""Botswana inflation: can the published CPI alone forecast inflation 1 to 12 months ahead?

Data: the checked monthly CPI series from github.com/abiableskit/botswana-open-stats (every Statistics Botswana
CPI release since 2012, parsed and checked three ways). Only CPI data is used: no exchange rates or fuel prices.

The idea behind the main method: annual inflation compares this month's price level with the same month a year
earlier. When forecasting h months ahead, 12 - h of the months inside that comparison are already published. So
most of a short-range forecast is arithmetic ("base effects"); only the h unknown months need a guess.

My design, fixed before looking at any test results:
  * Target: published annual inflation (all items) h = 1, 3, 6 and 12 months after the latest published month.
  * Methods:
      - No change: inflation stays where it is (the standard benchmark).
      - Base effects + momentum: the unknown months repeat the average monthly change of the last 3 months.
      - Base effects + season: the unknown months repeat the average change for that calendar month over 5 years.
      - Ridge regression and gradient boosting on CPI-only features (rates, momentum, components, base effect).
  * Selection period (target months 2017-01 to 2021-12): every method is scored; the one with the lowest mean
    absolute error at each horizon is chosen.
  * Test period (target months 2022-01 onwards): scored once. It includes the 2022 and 2026 price shocks.
    Every forecast uses only months published at its origin (expanding window, models retrained each month).
  * Uncertainty: 95% intervals for the gain over "no change" from a moving-block bootstrap (blocks of 12 months,
    because errors of overlapping forecasts are related). Forecast ranges use the chosen method's own test errors.

    python forecast.py [path/to/cpi_monthly.csv]    # prints results and writes forecast.json for the page
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
SRC = Path.home() / "Projects/botswana-open-stats/data/open/series/cpi_monthly.csv"

HORIZONS = (1, 3, 6, 12)
SELECTION = ("2017-01", "2021-12")
TEST_FROM = "2022-01"
N_BOOT = 2000
BLOCK = 12
METHODS = ["No change", "Base effects + momentum", "Base effects + season", "Ridge regression", "Gradient boosting"]
COMPONENTS = ["non_tradeables", "domestic_tradeables", "imported_tradeables"]


# ---------------------------------------------------------------- data

def load(path: Path = SRC) -> pd.DataFrame:
    """Monthly frame: chained all-items index, published inflation, component inflation.

    The series has used three index bases (September 2006, September 2016 and December 2018 = 100). For monthly
    changes each older base is rescaled onto the newest using the months published on both; inflation is used
    as published."""
    raw = pd.read_csv(path, dtype={"month": str, "base": str})
    idx = raw.pivot_table(index="month", columns=["measure", "base"], values="index", aggfunc="last")
    infl = raw.sort_values("base").groupby(["month", "measure"])["inflation"].last().unstack()
    months = pd.period_range(raw["month"].min(), raw["month"].max(), freq="M").strftime("%Y-%m")

    # Chain every older base onto the newest one, using the median ratio over the months both cover.
    bases = sorted({b for me, b in idx.columns if me == "all_items"}, reverse=True)
    level = idx[("all_items", bases[0])].reindex(months)
    for b in bases[1:]:
        older = idx[("all_items", b)].reindex(months)
        both = level.dropna().index.intersection(older.dropna().index)
        ratio = float((level[both] / older[both]).median()) if len(both) else 1.0
        level = level.fillna(older * ratio)
    df = pd.DataFrame(index=months)
    df["level"] = level
    df["infl"] = infl["all_items"].reindex(months)
    for c in COMPONENTS:
        df[c] = infl[c].reindex(months)
    df["m"] = np.log(df["level"]).diff()  # monthly log change
    if df[["level", "infl"]].isna().any().any():
        missing = df.index[df[["level", "infl"]].isna().any(axis=1)].tolist()
        raise ValueError(f"months missing from the CPI series: {missing[:12]}")
    return df


# ---------------------------------------------------------------- methods

def base_effect_forecast(df: pd.DataFrame, t: int, h: int, future_m: np.ndarray) -> float:
    """Annual inflation at t+h, given guesses for the h unknown monthly log changes after month t."""
    level_th = df["level"].iat[t] * np.exp(future_m.sum())
    base = df["level"].iat[t + h - 12]  # 12 months before the target: already published when h <= 12
    return 100 * (level_th / base - 1)


def momentum_m(df, t, h):
    return np.repeat(df["m"].iloc[t - 2: t + 1].mean(), h)


def seasonal_m(df, t, h):
    """Average change for each calendar month over the previous 5 years."""
    out = []
    for k in range(1, h + 1):
        same = [t + k - 12 * y for y in range(1, 6) if t + k - 12 * y >= 1]
        out.append(df["m"].iloc[same].mean())
    return np.array(out)


def features(df: pd.DataFrame, t: int, h: int) -> list[float]:
    m = df["m"]
    known = 100 * (np.exp(m.iloc[t + h - 11: t + 1].sum()) - 1) if h < 12 else 0.0  # part of the target already published
    return [
        df["infl"].iat[t],
        df["infl"].iat[t] - df["infl"].iat[t - 3],
        1200 * m.iloc[t - 2: t + 1].mean(),           # 3-month momentum, annualised
        1200 * m.iloc[t - 5: t + 1].mean(),           # 6-month momentum, annualised
        known,
        *[df[c].iat[t] for c in COMPONENTS],
        np.sin(2 * np.pi * int(df.index[t][5:]) / 12), np.cos(2 * np.pi * int(df.index[t][5:]) / 12),
    ]


def make_model(name: str):
    if name == "Ridge regression":
        return make_pipeline(StandardScaler(), Ridge(alpha=3.0))
    return GradientBoostingRegressor(n_estimators=200, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=0)


def first_origin(df: pd.DataFrame) -> int:
    return 61  # five years of monthly changes before the first forecast (needed by the seasonal method)


def forecasts(df: pd.DataFrame, h: int) -> pd.DataFrame:
    """Every method's forecast from every origin with a known outcome. Models see only data up to the origin."""
    rows = []
    n = len(df)
    for t in range(first_origin(df), n - h):
        target = df.index[t + h]
        row = {"origin": df.index[t], "target": target, "actual": df["infl"].iat[t + h],
               "No change": df["infl"].iat[t],
               "Base effects + momentum": base_effect_forecast(df, t, h, momentum_m(df, t, h)),
               "Base effects + season": base_effect_forecast(df, t, h, seasonal_m(df, t, h))}
        # Training pairs whose outcome was already published at origin t: s + h <= t.
        train = [s for s in range(13, t - h + 1)]
        if len(train) >= 36:
            X = np.array([features(df, s, h) for s in train])
            y = np.array([df["infl"].iat[s + h] - df["infl"].iat[s] for s in train])  # predict the change
            x_now = np.array([features(df, t, h)])
            for name in ("Ridge regression", "Gradient boosting"):
                row[name] = df["infl"].iat[t] + float(make_model(name).fit(X, y).predict(x_now)[0])
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- scoring

def mae(f: pd.DataFrame, method: str, lo: str, hi: str | None = None) -> float:
    sel = f[(f["target"] >= lo) & ((f["target"] <= hi) if hi else True)].dropna(subset=[method])
    return float((sel[method] - sel["actual"]).abs().mean())


def block_bootstrap_gain(err_base: np.ndarray, err_model: np.ndarray, seed: int = 0) -> tuple[float, float]:
    """95% interval for mean(|base error|) - mean(|model error|), resampling blocks of consecutive months."""
    rng = np.random.default_rng(seed)
    d = np.abs(err_base) - np.abs(err_model)
    n = len(d)
    starts = np.arange(0, max(n - BLOCK + 1, 1))
    stats = []
    for _ in range(N_BOOT):
        sample = np.concatenate([d[s: s + BLOCK] for s in rng.choice(starts, size=int(np.ceil(n / BLOCK)))])[:n]
        stats.append(sample.mean())
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))


def evaluate(df: pd.DataFrame) -> dict:
    out = {}
    for h in HORIZONS:
        f = forecasts(df, h)
        sel = {m: mae(f, m, *SELECTION) for m in METHODS if m in f}
        chosen = min(sel, key=sel.get)
        test = f[f["target"] >= TEST_FROM].dropna(subset=METHODS)
        test_mae = {m: float((test[m] - test["actual"]).abs().mean()) for m in METHODS}
        lo, hi = block_bootstrap_gain((test["No change"] - test["actual"]).to_numpy(),
                                      (test[chosen] - test["actual"]).to_numpy())
        errors = (test[chosen] - test["actual"]).to_numpy()
        out[h] = {
            "selection_mae": sel, "chosen": chosen, "test_mae": test_mae, "test_n": int(len(test)),
            "gain_vs_no_change": test_mae["No change"] - test_mae[chosen], "gain_ci": [lo, hi],
            "error_band": [float(np.percentile(errors, 10)), float(np.percentile(errors, 90))],
            # Built column by column: when "No change" is the chosen method, selecting it twice and renaming
            # would drop the "No change" series the page plots.
            "test": {"target": test["target"].tolist(), "actual": test["actual"].tolist(),
                     "No change": test["No change"].tolist(), "chosen": test[chosen].tolist()},
        }
    return out


PATH_MONTHS = 6  # the forward path stops where one method was chosen at every evaluated horizon (1, 3 and 6
                 # months); at 12 months "no change" was chosen, and switching methods mid-path would draw a jump
                 # that is an artefact of the switch, not a forecast.


def current_forecast(df: pd.DataFrame, results: dict) -> list[dict]:
    """Forecasts from the latest published month for 1-6 months ahead, using the method chosen at the nearest
    evaluated horizon, with a range from that method's 10th-90th percentile test errors."""
    t = len(df) - 1
    out = []
    for h in range(1, PATH_MONTHS + 1):
        ref = min(HORIZONS, key=lambda k: (abs(k - h), k))
        method = results[ref]["chosen"]
        if method == "No change":
            v = df["infl"].iat[t]
        elif method == "Base effects + momentum":
            v = base_effect_forecast(df, t, h, momentum_m(df, t, h))
        elif method == "Base effects + season":
            v = base_effect_forecast(df, t, h, seasonal_m(df, t, h))
        else:
            train = list(range(13, t - h + 1))
            X = np.array([features(df, s, h) for s in train])
            y = np.array([df["infl"].iat[s + h] - df["infl"].iat[s] for s in train])
            v = df["infl"].iat[t] + float(make_model(method).fit(X, y).predict(np.array([features(df, t, h)]))[0])
        target = (pd.Period(df.index[t], "M") + h).strftime("%Y-%m")
        lo, hi = results[ref]["error_band"]
        out.append({"month": target, "forecast": round(float(v), 2), "low": round(float(v - hi), 2),
                    "high": round(float(v - lo), 2), "method": method})
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC
    df = load(path)
    results = evaluate(df)
    cur = current_forecast(df, results)
    for h, r in results.items():
        print(f"h={h:>2}  chosen: {r['chosen']:<24}  test MAE " +
              "  ".join(f"{m.split()[0]}{'+m' if 'momentum' in m else '+s' if 'season' in m else ''}={v:.2f}"
                        for m, v in r["test_mae"].items()) +
              f"   gain vs no change {r['gain_vs_no_change']:+.2f} (95% {r['gain_ci'][0]:+.2f} to {r['gain_ci'][1]:+.2f}), n={r['test_n']}")
    print("latest", df.index[-1], df["infl"].iat[-1])
    for c in cur:
        print(c)
    out = {"latest_month": df.index[-1], "latest_inflation": float(df["infl"].iat[-1]),
           "selection": SELECTION, "test_from": TEST_FROM,
           "horizons": {str(h): {k: v for k, v in r.items()} for h, r in results.items()},
           "current": cur}
    (HERE / "forecast.json").write_text(json.dumps(out, separators=(",", ":"), default=float))


if __name__ == "__main__":
    main()
