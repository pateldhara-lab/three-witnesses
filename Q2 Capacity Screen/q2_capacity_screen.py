"""
Q2 capacity screen: Processed/side_by_side.csv -> Charts/Q2 Capacity Screen
Dispersion index by exporter and year (the strip chart) and the results table
by exporter. Prints the Spearman correlations, the expected dispersion line
and the Liberia / Peru matched pair ratio
"""


import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "Processed" / "side_by_side.csv"
OUT = ROOT / "Charts" / "Q2 Capacity Screen"

COUNTRIES = ["AUS", "BRA", "ZAF", "PER", "LBR"]
NAMES = {"AUS": "Australia", "BRA": "Brazil", "ZAF": "South Africa",
         "PER": "Peru", "LBR": "Liberia"}
SPI = {"AUS": 89.0, "BRA": 82.3, "PER": 82.0, "ZAF": 81.3, "LBR": 59.1}
SPI_CUT = 80  # higher SPI group = above this
MIN_MONTHS = 6  # a year needs this many months to count
REPEATS = 2000  # bootstrap draws for the matched pair ratio

# Let's use the first of these fonts the computer has
installed = {f.name for f in font_manager.fontManager.ttflist}
for name in ["Aptos", "Inter", "Liberation Sans", "DejaVu Sans"]:
    if name in installed:
        plt.rcParams["font.family"] = name
        break

# First order of business - months where both the exporter and the ship
# record are above zero all the way to the latest month we have
side = pd.read_csv(TABLE)
side["month"] = pd.to_datetime(side["month"])
side = side[(side["exporter_t"] > 0) & (side["ship_t"] > 0)].copy()
side["year"] = side["month"].dt.year
side["log_ratio"] = 100 * np.log(side["ship_t"] / side["exporter_t"])

# Part 1 - annual dispersion, one row per exporter and year
# sd of the log ratio inside the year so coverage drops out
#  Keeping the squares and degrees of freedom for pooling
rows = []
for code in COUNTRIES:
    block = side[side["country"] == code]
    for year, part in block.groupby("year"):
        n = len(part)
        if n < MIN_MONTHS:
            continue
        g = part["log_ratio"].to_numpy()
        squares = ((g - g.mean()) ** 2).sum()
        rows.append({"country": code, "year": year, "months": n,
                     "size_mt": part["exporter_t"].mean() / 1e6,
                     "squares": squares, "df": n - 1,
                     "annual_dispersion": np.sqrt(squares / (n - 1))})
years = pd.DataFrame(rows)

# 2 - pooled dispersion one row per exporter
country_rows = []
for code in COUNTRIES:
    mine = years[years["country"] == code]
    block = side[side["country"] == code]
    country_rows.append({"country": code, "spi": SPI[code],
                         "size_mt": block["exporter_t"].mean() / 1e6,
                         "dispersion": np.sqrt(mine["squares"].sum()
                                               / mine["df"].sum())})
countries = pd.DataFrame(country_rows).set_index("country")


ranks = countries[["dispersion", "spi", "size_mt"]].rank()
print("Spearman, dispersion with SPI: %.1f, with size: %.1f, SPI with size: "
      "%.1f" % (ranks["dispersion"].corr(ranks["spi"]),
                ranks["dispersion"].corr(ranks["size_mt"]),
                ranks["spi"].corr(ranks["size_mt"])))

#3 expected dispersion and the dispersion index
# OLS of ln(annual dispersion) on ln(size) on the higher SPI group only
higher = [c for c in COUNTRIES if SPI[c] > SPI_CUT]
fit_part = years[years["country"].isin(higher)]
b, a = np.polyfit(np.log(fit_part["size_mt"]),
                  np.log(fit_part["annual_dispersion"]), 1)
print("expected dispersion: a = %.2f, b = %.2f, %d country-years"
      % (a, b, len(fit_part)))

years["expected"] = np.exp(a + b * np.log(years["size_mt"]))
years["dispersion_index"] = years["annual_dispersion"] / years["expected"]
countries["expected_at_mean_size"] = np.exp(a + b
                                            * np.log(countries["size_mt"]))
countries["median_index"] = years.groupby("country")[
    "dispersion_index"].median()
countries["years"] = years.groupby("country").size()
countries["years_above_1"] = years.groupby("country")[
    "dispersion_index"].apply(lambda x: int(((x > 1).sum())))

# The screen 
order = countries["median_index"].sort_values(ascending=False)
print("median dispersion index, highest first:",
      ", ".join("%s %.2f" % (c, order[c]) for c in order.index))
print("Liberia ranks %d of %d" % (list(order.index).index("LBR") + 1,
                                  len(order)))

# Part 4 - matched pair ratio for Liberia over Peru (closest in size)
# resample years 
peru = years[years["country"] == "PER"].set_index("year")
liberia = years[years["country"] == "LBR"].set_index("year")
common = sorted(set(peru.index) & set(liberia.index))


def pooled(part, picked):
    """Pooled within-year sd over the picked years."""
    return np.sqrt(part.loc[picked, "squares"].sum()
                   / part.loc[picked, "df"].sum())


pair = pooled(liberia, common) / pooled(peru, common)
rng = np.random.default_rng(20261201)
draws = []
for i in range(REPEATS):
    picked = rng.choice(common, size=len(common), replace=True)
    draws.append(pooled(liberia, picked) / pooled(peru, picked))
low, high = np.percentile(draws, [5, 95])
print("matched pair ratio Liberia / Peru: %.2f (90%% interval %.2f to %.2f, "
      "%d years)" % (pair, low, high, len(common)))

# Table of Q2 results by exporter
OUT.mkdir(parents=True, exist_ok=True)
table = countries[["spi", "size_mt", "dispersion", "expected_at_mean_size",
                   "median_index", "years_above_1", "years"]]
table.round(3).to_csv(OUT / "q2_results_by_exporter.csv")
print(table.round(2).to_string())
print(f"wrote {len(table)} rows to {OUT / 'q2_results_by_exporter.csv'}")

# The dispersion index strip chart
spi_order = sorted(COUNTRIES, key=lambda c: SPI[c], reverse=True)
fig, ax = plt.subplots(figsize=(7.6, 3.4), dpi=250)
for i in range(len(spi_order)):
    code = spi_order[i]
    y = len(spi_order) - 1 - i
    mine = years[years["country"] == code]
    ax.scatter(mine["dispersion_index"], [y] * len(mine), s=40,
               color="#9AA5AE", alpha=0.6, zorder=2)
    median = countries.loc[code, "median_index"]
    ax.scatter([median], [y], s=190, zorder=3, linewidth=1.8,
               color="#FFD347" if code == "LBR" else "white",
               edgecolor="#0E2841")
    ax.text(-0.02, y + 0.12, NAMES[code], transform=ax.get_yaxis_transform(),
            ha="right", fontsize=11, color="#0E2841",
            fontweight="bold" if code == "LBR" else "normal")
    ax.text(-0.02, y - 0.22, "SPI %.1f, %.1f Mt a month" % (
            SPI[code], countries.loc[code, "size_mt"]),
            transform=ax.get_yaxis_transform(), ha="right", fontsize=8.5,
            color="#5F6B76")
    ax.text(1.01, y, "median %.2f" % median,
            transform=ax.get_yaxis_transform(), va="center", fontsize=10,
            color="#0E2841", fontweight="bold" if code == "LBR" else "normal")
ax.axvline(1, color="#0E2841", linewidth = 1.5, linestyle="--", zorder=1)
ax.text(1.03, len(spi_order) - 0.45, "as size predicts", fontsize=9,
        color="#0E2841")
ax.set_xscale("log")
ax.set_xlim(0.2, 4)
ax.set_xticks([0.25, 0.5, 1, 2, 4])
ax.set_xticklabels(["0.25", "0.5", "1", "2", "4"], fontsize=10)
ax.minorticks_off()
ax.set_ylim(-0.6, len(spi_order) - 0.3)
ax.set_yticks([])
ax.set_xlabel("Dispersion index (annual dispersion / expected at the "
              "exporter's size), log scale", fontsize=10, color="#595959")
ax.grid(axis="x", color="#D9DEE3", linewidth=0.8)
ax.set_axisbelow(True)
for edge in ["top", "right", "left"]:
    ax.spines[edge].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "q2_index_strip.png", facecolor="white")
plt.close(fig)
