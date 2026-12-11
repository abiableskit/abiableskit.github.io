"""Exhibits for the fuel-routes article (PNG, site palette)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import analysis as A

NAVY, AMBER, BLUE, GREY, GRID, TICK = "#0b2341", "#c47f17", "#0063a6", "#b7c0cc", "#e6eaef", "#5a6472"
plt.rcParams.update({"font.size": 13, "axes.edgecolor": GRID, "axes.labelcolor": TICK, "xtick.color": TICK,
                     "ytick.color": TICK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "figure.dpi": 150})
b = A.build()
T = b["origins"]


def shares():
    years = list(T)
    fig, ax = plt.subplots(figsize=(7.8, 4.4))
    bottom = [0] * len(years)
    for p, c, lab in (("710", NAVY, "South Africa"), ("516", AMBER, "Namibia"), ("508", BLUE, "Mozambique")):
        v = [T[y].get(p, {}).get("share_pct", 0) for y in years]
        ax.bar(years, v, bottom=bottom, color=c, width=0.62, label=lab)
        bottom = [x + z for x, z in zip(bottom, v)]
    rest = [100 - x for x in bottom]
    ax.bar(years, rest, bottom=bottom, color=GREY, width=0.62, label="Other")
    ax.axhline(60, color="#9e1b32", lw=1.4, ls=(0, (4, 3)))
    for i, y in enumerate(years):
        ax.text(i, T[y]["710"]["share_pct"] / 2, f'{T[y]["710"]["share_pct"]:.0f}%', ha="center", va="center", color="white", fontsize=12, fontweight="bold")
    ax.set_ylim(0, 100); ax.set_yticks(range(0, 101, 20)); ax.set_yticklabels([f"{t}%" for t in range(0, 101, 20)])
    ax.grid(axis="y", color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    fig.tight_layout(); fig.savefig("shares.png", transparent=False, facecolor="white"); plt.close(fig)


def prices():
    per = b["namibia_vs_sa_pct"]
    years = list(per)
    sa = [T[y]["710"]["usd_per_t"] for y in years]; nam = [T[y]["516"]["usd_per_t"] for y in years]
    fig, ax = plt.subplots(figsize=(7.8, 4.4))
    x = range(len(years))
    ax.plot(x, sa, color=NAVY, lw=2.6, marker="o"); ax.plot(x, nam, color=AMBER, lw=2.6, marker="o")
    for i, y in enumerate(years):
        ax.text(i, max(sa[i], nam[i]) + 45, (f"{per[y]:+.0f}%" if round(per[y]) else "0%"), ha="center", color=TICK, fontsize=11)
    ax.set_xticks(list(x)); ax.set_xticklabels(years); ax.set_ylim(0, 1400)
    ax.set_yticks(range(0, 1401, 200)); ax.set_yticklabels([f"${t:,}" for t in range(0, 1401, 200)])
    ax.grid(axis="y", color=GRID); ax.set_axisbelow(True); ax.tick_params(length=0)
    fig.tight_layout(); fig.savefig("prices.png", facecolor="white"); plt.close(fig)


def freight():
    ys = b["freight_years"]
    lab = [y["year"] + ("*" if y["months"] < 12 else "") for y in ys]; v = [y["share_pct"] for y in ys]
    fig, ax = plt.subplots(figsize=(7.8, 4.4))
    x = list(range(len(v)))
    k = [y["year"] for y in ys].index("2024/25")
    ax.axvspan(k - 0.5, len(v) - 0.5, color="#f3eee4", zorder=0)
    ax.text(k - 0.4, 3.62, "After the April 2024\nimport mandate", color=TICK, fontsize=11)
    ax.plot(x, v, color=NAVY, lw=2.6, marker="o", zorder=3)
    for i, z in enumerate(v):
        ax.text(i, z + 0.06, f"{z:.1f}", ha="center", color=TICK, fontsize=10)
    ax.set_xticks(x); ax.set_xticklabels(lab)
    ax.set_ylim(3.5, 5); ax.set_yticks([3.5, 4, 4.5, 5]); ax.set_yticklabels(["3.5%", "4.0%", "4.5%", "5.0%"])
    ax.tick_params(axis="x", labelrotation=45, length=0); ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig("freight.png", facecolor="white"); plt.close(fig)


if __name__ == "__main__":
    shares(); prices(); freight()
