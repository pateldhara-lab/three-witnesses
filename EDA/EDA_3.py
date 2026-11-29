"""
EDA 3, Q3 guesses: side_by_side.csv -> Charts/guesses_table.csv and charts
Report 2 Figure 4 and the two slide charts
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "Charts"
CHARTS.mkdir(exist_ok=True)

COUNTRIES = ["AUS", "BRA", "ZAF", "PER", "LBR"]
NAMES = {"AUS": "Australia", "BRA": "Brazil", "ZAF": "South Africa",
         "PER": "Peru", "LBR": "Liberia"}
TEST_START = "2022-01-01"       # guesses are scored from here on
SECOND_PERIOD = "2024-01-01"    # 2022-23 first period, 2024-26 second
WINDOWS = [12, 6]               # months the ship guess looks back (12 is ours)
BAR = 10                        # ship guess must beat the simple one by 10%

SHIP, SHIP_LIGHT = "#FFD347", "#FFE9A8"
GREY, NAVY, MUTED = "#9AA5B1", "#0E2841", "#5F6B76"

# spin the font wheel
installed = {f.name for f in font_manager.fontManager.ttflist}
for name in ["Aptos", "Inter", "Liberation Sans", "DejaVu Sans"]:
    if name in installed:
        plt.rcParams["font.family"] = name
        break



side = pd.read_csv(ROOT / "Processed" / "side_by_side.csv")
months = sorted(side["month"].unique())


rows = []
for window in WINDOWS:
    need = window // 2      # ratios needed out of the 12
    for code in COUNTRIES:
        block = side[side["country"] == code].set_index("month")
        block = block.reindex(months)
        exporter = block["exporter_t"].tolist()
        ship = block["ship_t"].tolist()

        last_year, last_month, ship_ratio = [], [], []
        for i in range(len(months)):
            # same month last year and last month
            last_year.append(exporter[i - 12] if i >= 12 else np.nan)
            last_month.append(exporter[i - 1] if i >= 1 else np.nan)

            # this month's ships divided by ship / exporter ratio of the
            # months before this one (average of the months that have both)
            ratios = []
            for j in range(max(0, i - window), i):
                if (pd.notna(exporter[j]) and pd.notna(ship[j])
                        and exporter[j] > 0):
                    ratios.append(ship[j] / exporter[j])
            if len(ratios) >= need and pd.notna(ship[i]):
                ship_ratio.append(ship[i] / (sum(ratios) / len(ratios)))
            else:
                ship_ratio.append(np.nan)

        # score the guesses
        guesses = pd.DataFrame({"month": months, "actual": exporter,
                                "last_year": last_year,
                                "last_month": last_month,
                                "ship_ratio": ship_ratio}).dropna()
        guesses = guesses[(guesses["month"] >= TEST_START)
                          & (guesses["actual"] > 0)]
        periods = [("all", guesses),
                   ("2022-23", guesses[guesses["month"] < SECOND_PERIOD]),
                   ("2024-26", guesses[guesses["month"] >= SECOND_PERIOD])]
        for label, part in periods:
            row = {"window_months": window, "country": code,
                   "period": label, "months": len(part)}
            for guess in ["last_year", "last_month", "ship_ratio"]:
                # average miss = mean absolute % error against the official
                miss = (part[guess] - part["actual"]).abs() / part["actual"]
                row[guess] = 100 * miss.mean()
            rows.append(row)

table = pd.DataFrame(rows)
table["best_simple"] = table[["last_year", "last_month"]].min(axis=1)
table["best_ship"] = table["ship_ratio"]
# gain = how much smaller the ship miss is than the best simple miss
table["gain_pct"] = 100 * (1 - table["best_ship"] / table["best_simple"])
table["clears_bar"] = table["gain_pct"] >= BAR
shown = table.copy()
for column in ["last_year", "last_month", "ship_ratio", "best_simple",
               "best_ship", "gain_pct"]:
    shown[column] = shown[column].round(1)
shown.to_csv(CHARTS / "guesses_table.csv", index=False)
print(shown.to_string(index=False))

for window in WINDOWS:
    for label in ["2022-23", "2024-26"]:
        part = table[(table["window_months"] == window)
                     & (table["period"] == label)]
        print(window, "month window,", label, "- countries that clear the "
              "%d%% bar:" % BAR, int(part["clears_bar"].sum()), "of",
              len(part))

# From here on only our own window (12 months)
ours = table[table["window_months"] == WINDOWS[0]]
first = ours[ours["period"] == "2022-23"].set_index("country")
second = ours[ours["period"] == "2024-26"].set_index("country")
overall = ours[ours["period"] == "all"].set_index("country")
x = np.arange(len(COUNTRIES))


# Report 2 Figure 4: chart A = gain chart B = the average miss
def label_bars(ax, bars, fmt, size=6.5):
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.012 * ax.get_ylim()[1],
                fmt.format(bar.get_height()), ha="center", va="bottom",
                fontsize=size, color=NAVY)


fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.5, 2.75), dpi=300)
w = 0.38
edge = dict(edgecolor=NAVY, linewidth=0.5)

b1 = a1.bar(x - w / 2, [first.loc[c, "gain_pct"] for c in COUNTRIES], w,
            color=SHIP_LIGHT, label="2022 to 2023", **edge)
b2 = a1.bar(x + w / 2, [second.loc[c, "gain_pct"] for c in COUNTRIES], w,
            color=SHIP, label="from 2024", **edge)
a1.set_ylim(0, 80)
a1.axhline(BAR, color=NAVY, linestyle="--", linewidth=0.8,
           label="%d%% pass mark" % BAR)
label_bars(a1, b1, "{:.0f}")
label_bars(a1, b2, "{:.0f}")
a1.set_title("A. How much more accurate the ship estimate is (%)",
             fontsize=7.5, color=NAVY, loc="left", fontweight="bold", pad=14)
a1.text(0, 1.015, "Gain over the better simple estimate. Higher is better.",
        transform=a1.transAxes, fontsize=6.3, color=MUTED, va="bottom")
a1.legend(frameon=False, fontsize=6.5, loc="upper right", handlelength=1.2)

c1 = a2.bar(x - w / 2, [overall.loc[c, "best_simple"] for c in COUNTRIES], w,
            color=GREY, label="Better simple estimate", **edge)
c2 = a2.bar(x + w / 2, [overall.loc[c, "best_ship"] for c in COUNTRIES], w,
            color=SHIP, label="Ship estimate", **edge)
a2.set_ylim(0, 35)
label_bars(a2, c1, "{:.1f}")
label_bars(a2, c2, "{:.1f}")
a2.set_title("B. How far off each estimate is (%)", fontsize=7.5, color=NAVY,
             loc="left", fontweight="bold", pad=14)
a2.text(0, 1.015, "Average error over all test months. Lower is better.",
        transform=a2.transAxes, fontsize=6.3, color=MUTED, va="bottom")
a2.legend(frameon=False, fontsize=6.5, loc="upper left", handlelength=1.2)

for ax in (a1, a2):
    ax.set_xticks(x)
    ax.set_xticklabels(["Australia", "Brazil", "S. Africa", "Peru", "Liberia"],
                       fontsize=6.5, color=NAVY)
    ax.tick_params(axis="y", labelsize=6.5, colors=MUTED, length=2)
    ax.tick_params(axis="x", length=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GREY)
    ax.grid(axis="y", color="#E3E7EB", linewidth=0.5)
    ax.set_axisbelow(True)
fig.tight_layout(w_pad=1.6)
fig.savefig(CHARTS / "report2_fig4_ship_guess.png", facecolor="white")
plt.close(fig)


def tidy(ax, ylabel):
    for edge in ["top", "right"]:
        ax.spines[edge].set_visible(False)
    ax.spines["left"].set_color("#C9D2DA")
    ax.spines["bottom"].set_color("#C9D2DA")
    ax.tick_params(labelsize=11, colors="#595959", length=0)
    ax.set_ylabel(ylabel, fontsize=11, color="#595959")
    ax.grid(axis="y", color="#E3E8EC", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(range(len(COUNTRIES)))
    ax.set_xticklabels([NAMES[c] for c in COUNTRIES])


fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=250)
bars_one = ax.bar(x - 0.19, [first.loc[c, "gain_pct"] for c in COUNTRIES],
                  0.36, color=SHIP_LIGHT, label="2022-23", zorder=3)
bars_two = ax.bar(x + 0.19, [second.loc[c, "gain_pct"] for c in COUNTRIES],
                  0.36, color=SHIP, label="2024-26", zorder=3)
for bars in [bars_one, bars_two]:
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                "%.0f" % bar.get_height(), ha="center", va="bottom",
                fontsize=11, color=NAVY)
ax.axhline(BAR, color=NAVY, linewidth=1.4, linestyle="--", zorder=4,
           label="Bar to clear: %d%%" % BAR)
ax.set_ylim(0, 80)
tidy(ax, "Gain over the best simple guess (%)")
ax.legend(frameon=False, fontsize=11, loc="upper right", ncol=1)
fig.tight_layout()
fig.savefig(CHARTS / "guesses_gain.png", facecolor="white")
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=250)
bars_simple = ax.bar(x - 0.19, [overall.loc[c, "best_simple"]
                                for c in COUNTRIES],
                     0.36, color=GREY, label="Best simple guess", zorder=3)
bars_ship = ax.bar(x + 0.19, [overall.loc[c, "best_ship"]
                              for c in COUNTRIES],
                   0.36, color=SHIP, label="Ship-based guess", zorder=3)
for bars in [bars_simple, bars_ship]:
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.4,
                "%.1f" % bar.get_height(), ha="center", va="bottom",
                fontsize=11, color=NAVY)
ax.set_ylim(0, 35)
tidy(ax, "Average miss each month (%)")
ax.legend(frameon=False, fontsize=11, loc="upper left")
fig.tight_layout()
fig.savefig(CHARTS / "guesses_miss.png", facecolor="white")
plt.close(fig)
