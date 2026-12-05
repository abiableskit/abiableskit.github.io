"""Botswana inflation: can the published CPI alone forecast inflation 1 to 12 months ahead?

Data: the checked monthly CPI series from github.com/abiableskit/botswana-open-stats (every Statistics Botswana
CPI release since 2012, parsed and checked three ways), plus two outside series from FRED (fred.stlouisfed.org):
the monthly Brent oil price (MCOILBRENTEU) and rand per US dollar (EXSFUS), combined as oil priced in rand. Botswana
imports most of its fuel and goods through South Africa, and pump prices follow oil in rand with a lag.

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
  * Added after that first test was scored (so labelled on the page): "Base effects + fuel", which shifts the
    seasonal path by how much oil in rand has moved, and a second, larger test with no human choice in it. At
    every month the method with the lowest error over the previous 36 published outcomes is used ("real-time
    choice"), and that is scored over every month from 2015 on.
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
METHODS = ["No change", "Base effects + momentum", "Base effects + season", "Base effects + fuel", "Ridge regression",
           "Gradient boosting"]
EXTERNAL = HERE / "external"
REALTIME_WINDOW = 36   # months of published outcomes used to pick a method in real time
REALTIME_FROM = "2015-01"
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
    drivers = load_drivers()
    if drivers is not None:
        df["oil_zar"] = drivers.reindex(months)
    if df[["level", "infl"]].isna().any().any():
        missing = df.index[df[["level", "infl"]].isna().any(axis=1)].tolist()
        raise ValueError(f"months missing from the CPI series: {missing[:12]}")
    return df


def load_drivers(folder: Path = EXTERNAL) -> pd.Series | None:
    """log(Brent in rand) by month, from the FRED CSVs. Month t's average is known when month t's CPI comes out."""
    try:
        oil = pd.read_csv(folder / "MCOILBRENTEU.csv", index_col=0).iloc[:, 0]
        zar = pd.read_csv(folder / "EXSFUS.csv", index_col=0).iloc[:, 0]
    except FileNotFoundError:
        return None
    s = np.log(pd.to_numeric(oil, errors="coerce") * pd.to_numeric(zar, errors="coerce")).dropna()
    s.index = pd.to_datetime(s.index).strftime("%Y-%m")
    return s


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


def fuel_x(df: pd.DataFrame, t: int) -> list[float]:
    """Moves in oil priced in rand up to month t: over the last 1, 3 and 6 months (log points)."""
    o = df["oil_zar"]
    return [o.iat[t] - o.iat[t - 1], o.iat[t] - o.iat[t - 3], o.iat[t] - o.iat[t - 6]]


def fuel_m(df: pd.DataFrame, t: int, h: int) -> np.ndarray:
    """Seasonal path, shifted by the average extra monthly change that past oil-in-rand moves were followed by.
    The shift is a small ridge regression trained only on outcomes published by month t."""
    seas = seasonal_m(df, t, h)
    train = [s for s in range(61, t - h + 1) if not np.isnan(fuel_x(df, s)).any()]
    if len(train) < 36 or np.isnan(fuel_x(df, t)).any():
        return seas
    X = np.array([fuel_x(df, s) for s in train])
    y = np.array([df["m"].iloc[s + 1: s + h + 1].mean() - seasonal_m(df, s, h).mean() for s in train])
    model = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(X, y)
    return seas + float(model.predict(np.array([fuel_x(df, t)]))[0])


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
        if "oil_zar" in df:
            row["Base effects + fuel"] = base_effect_forecast(df, t, h, fuel_m(df, t, h))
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


def realtime_choice(f: pd.DataFrame, methods: list[str], window: int = REALTIME_WINDOW) -> pd.Series:
    """At each origin, the forecast of whichever method had the lowest error over the last `window` outcomes
    already published at that origin (target <= origin). Nothing about the future is used."""
    out = []
    origins = pd.PeriodIndex(f["origin"], freq="M")
    targets = pd.PeriodIndex(f["target"], freq="M")
    for i in range(len(f)):
        past = (targets <= origins[i]) & (targets > origins[i] - window)
        hist = f[past].dropna(subset=methods)
        if len(hist) < window // 2:
            out.append(np.nan)
            continue
        best = min(methods, key=lambda m: (hist[m] - hist["actual"]).abs().mean())
        out.append(f[best].iat[i])
    return pd.Series(out, index=f.index)


def evaluate(df: pd.DataFrame) -> dict:
    out = {}
    methods = [m for m in METHODS if m != "Base effects + fuel" or "oil_zar" in df]
    for h in HORIZONS:
        f = forecasts(df, h)
        sel = {m: mae(f, m, *SELECTION) for m in methods if m in f}
        chosen = min(sel, key=sel.get)
        test = f[f["target"] >= TEST_FROM].dropna(subset=methods)
        test_mae = {m: float((test[m] - test["actual"]).abs().mean()) for m in methods}
        # The larger test: real-time choice against "no change", every month from REALTIME_FROM.
        f["Real-time choice"] = realtime_choice(f, methods)
        rt = f[f["target"] >= REALTIME_FROM].dropna(subset=["Real-time choice"])
        rt_lo, rt_hi = block_bootstrap_gain((rt["No change"] - rt["actual"]).to_numpy(),
                                            (rt["Real-time choice"] - rt["actual"]).to_numpy())
        realtime = {"n": int(len(rt)), "from": rt["target"].iat[0],
                    "mae": float((rt["Real-time choice"] - rt["actual"]).abs().mean()),
                    "mae_no_change": float((rt["No change"] - rt["actual"]).abs().mean()), "gain_ci": [rt_lo, rt_hi]}
        realtime["gain"] = realtime["mae_no_change"] - realtime["mae"]
        lo, hi = block_bootstrap_gain((test["No change"] - test["actual"]).to_numpy(),
                                      (test[chosen] - test["actual"]).to_numpy())
        errors = (test[chosen] - test["actual"]).to_numpy()
        out[h] = {
            "selection_mae": sel, "chosen": chosen, "test_mae": test_mae, "test_n": int(len(test)),
            "realtime": realtime,
            "gain_vs_no_change": test_mae["No change"] - test_mae[chosen], "gain_ci": [lo, hi],
            "error_band": [float(np.percentile(errors, 10)), float(np.percentile(errors, 90))],
            # Built column by column: when "No change" is the chosen method, selecting it twice and renaming
            # would drop the "No change" series the page plots.
            "test": {"target": test["target"].tolist(), "actual": test["actual"].tolist(),
                     "No change": test["No change"].tolist(), "chosen": test[chosen].tolist()},
        }
    return out


def path_months(results: dict) -> int:
    """The forward path runs only as far as a method other than "no change" was chosen, counting up from 1 month.
    Past that, nothing beat assuming inflation stays put, and switching methods would draw a jump that is an
    artefact of the switch, not a forecast."""
    last = 0
    for h in sorted(results):
        if results[h]["chosen"] == "No change":
            break
        last = h
    return last


def current_forecast(df: pd.DataFrame, results: dict) -> list[dict]:
    """Forecasts from the latest published month, using the method chosen at the nearest evaluated horizon, with
    a range from that method's 10th-90th percentile test errors."""
    t = len(df) - 1
    out = []
    for h in range(1, path_months(results) + 1):
        ref = min(HORIZONS, key=lambda k: (abs(k - h), k))
        method = results[ref]["chosen"]
        if method == "No change":
            v = df["infl"].iat[t]
        elif method == "Base effects + momentum":
            v = base_effect_forecast(df, t, h, momentum_m(df, t, h))
        elif method == "Base effects + season":
            v = base_effect_forecast(df, t, h, seasonal_m(df, t, h))
        elif method == "Base effects + fuel":
            v = base_effect_forecast(df, t, h, fuel_m(df, t, h))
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
              "  ".join(f"{m}={v:.2f}" for m, v in r["test_mae"].items()) +
              f"   gain {r['gain_vs_no_change']:+.2f} (95% {r['gain_ci'][0]:+.2f} to {r['gain_ci'][1]:+.2f}), n={r['test_n']}")
        rt = r["realtime"]
        print(f"      real-time choice from {rt['from']}: MAE {rt['mae']:.2f} vs no change {rt['mae_no_change']:.2f}, "
              f"gain {rt['gain']:+.2f} (95% {rt['gain_ci'][0]:+.2f} to {rt['gain_ci'][1]:+.2f}), n={rt['n']}")
    print("latest", df.index[-1], df["infl"].iat[-1])
    for c in cur:
        print(c)
    out = {"latest_month": df.index[-1], "latest_inflation": float(df["infl"].iat[-1]),
           "selection": SELECTION, "test_from": TEST_FROM, "realtime_window": REALTIME_WINDOW,
           "horizons": {str(h): {k: v for k, v in r.items()} for h, r in results.items()},
           "current": cur}
    (HERE / "forecast.json").write_text(json.dumps(out, separators=(",", ":"), default=float))


if __name__ == "__main__":
    main()
