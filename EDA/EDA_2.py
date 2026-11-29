"""
EDA 2, Q1 noise: side_by_side.csv -> Charts/noise_table.csv and chart
Worked example (made-up numbers) and the noise on the real records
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

SHIP, SHIP_INK = "#FFD347", "#8F6D00"
IMPORTER, IMPORTER_INK = "#84E291", "#1F852E"
EXPORTER, EXPORTER_INK = "#5A97E0", "#2773CE"
NAVY, MUTED, TINT = "#0E2841", "#5F6B76", "#FFE9A8"

# random font part 2
installed = {f.name for f in font_manager.fontManager.ttflist}
for name in ["Aptos", "Inter", "Liberation Sans", "DejaVu Sans"]:
    if name in installed:
        plt.rcParams["font.family"] = name
        break


# (Presentation 2 slides 8 to 10)
# example data only (Mt) not actual project data
# Slide 8 first
# YoY change is year 2 minus year 1
year_one = [20.1, 18.7, 21.4]
year_two = [20.5, 18.4, 20.0]
for i in range(len(year_one)):
    print("month", i + 1, round(year_two[i] - year_one[i], 1))

# Slide 9: 10 changes for exporter and ships
exporter = [0.4, -0.3, -1.4, 1.8, -1.0, 0.3, -2.0, 1.4, 1.2, 0.9]
ships = [2.0, -0.5, -0.8, 1.9, -0.4, 1.1, -2.2, 0.6, 1.9, 0.3]
n = len(exporter)
exporter_mean = sum(exporter) / n   # = 0.13
ships_mean = sum(ships) / n         # = 0.39
exporter_off = []
ships_off = []
for i in range(n):
    exporter_off.append(exporter[i] - exporter_mean)
    ships_off.append(ships[i] - ships_mean)

# multiply month by month then add the ten products and divide by n - 1
products = []
for i in range(n):
    products.append(exporter_off[i] * ships_off[i])
cov_exporter_ships = sum(products) / (n - 1)    # = 1.50
var_exporter = sum(x * x for x in exporter_off) / (n - 1)   # = 1.62
var_ships = sum(x * x for x in ships_off) / (n - 1)         # = 1.92
print("exporter variance", round(var_exporter, 2))
print("ships variance", round(var_ships, 2))
print("exporter and ships covariance", round(cov_exporter_ships, 2))

# The importers' 10 are not on the slides, we take their 3 
# vars straight from the matrix on slide 9
var_importers = 2.68
cov_exporter_importers = 1.50
cov_ships_importers = 1.47

# Slide 10
# C(with second) x C(with third) / C(second with third)
signal_exporter = cov_exporter_ships * cov_exporter_importers \
    / cov_ships_importers                                   # = 1.53
signal_ships = cov_exporter_ships * cov_ships_importers \
    / cov_exporter_importers                                # = 1.47
signal_importers = cov_exporter_importers * cov_ships_importers \
    / cov_exporter_ships                                    # = 1.47


# matrix numbers with two decimals -> round first 
variances = {"exporter": round(var_exporter, 2), "ships": round(var_ships, 2),
             "importers": var_importers}
signals = {"exporter": round(signal_exporter, 2),
           "ships": round(signal_ships, 2),
           "importers": round(signal_importers, 2)}
lines = ["record,variance,signal,noise,noise_to_signal"]
for record in variances:
    noise = round(variances[record] - signals[record], 2)
    ratio = (noise / signals[record]) ** 0.5
    lines.append("%s,%.2f,%.2f,%.2f,%.2f" % (record, variances[record],
                                             signals[record], noise, ratio))
    print(record, signals[record], noise, round(ratio, 2))
with open(CHARTS / "worked_example.csv", "w") as file:
    file.write("\n".join(lines) + "\n")


# Presentation 2 slides 12 and 13
side = pd.read_csv(ROOT / "Processed" / "side_by_side.csv")
side["month"] = pd.to_datetime(side["month"])
months = pd.date_range("2019-01-01", "2024-12-01", freq="MS")


def triple_collocation(exporter, importer, ship):
    """Noise /  signal for each record.
    NA when noise comes out negative."""
    data = np.column_stack([exporter, importer, ship])
    data = data[~np.isnan(data).any(axis=1)]
    cov = np.cov(data, rowvar=False)
    out = []
    for i in range(3):
        j, k = [m for m in range(3) if m != i]
        signal = cov[i, j] * cov[i, k] / cov[j, k]
        noise = cov[i, i] - signal
        if noise < 0 or signal <= 0:
            out.append(np.nan)
        else:
            out.append(np.sqrt(noise / signal))
    return out, len(data)


rows = []
for code in COUNTRIES:
    block = side[side["country"] == code].set_index("month").reindex(months)
    exporter = block["exporter_t"].to_numpy().copy()
    importer = block["importer_aligned_total_t"].to_numpy().copy()
    ship = block["ship_t"].to_numpy().copy()
    # filter out months with errors in all 3 records 
    bad = block["flag"].isin(["missing", "known_source_error"]).to_numpy()
    exporter[bad], importer[bad], ship[bad] = np.nan, np.nan, np.nan

    # YoY change = a month minus the same month a year earlier
    # (72 months become 60)
    estimates, used = triple_collocation(exporter[12:] - exporter[:-12],
                                         importer[12:] - importer[:-12],
                                         ship[12:] - ship[:-12])
    rows.append({"country": code, "rows_used": used,
                 "exporter": estimates[0], "importer": estimates[1],
                 "ship": estimates[2]})
noise = pd.DataFrame(rows)
noise.round(3).to_csv(CHARTS / "noise_table.csv", index=False)
print(noise.round(2).to_string())


# the dot plot of the real estimates
fig = plt.figure(figsize=(7.0, 4.26), dpi=250)
ax = fig.add_axes([0.2, 0.14, 0.78, 0.84])
ax.set_xlim(0, 3.6)
ax.set_ylim(3.3, 0)
ax.axvspan(0.1, 0.4, color=TINT, zorder=0)
ax.text(0.12, 0.28, "Noise planted in the test: 0.1 to 0.4", fontsize=10,
        fontweight="bold", color=NAVY, va="center")
for edge in ["top", "right", "left"]:
    ax.spines[edge].set_visible(False)
ax.set_yticks([])
ax.set_xticks([0, 1, 2, 3])
ax.tick_params(axis="x", labelsize=11, colors="#595959")
ax.set_xlabel("Noise as a multiple of the real month-to-month movement",
              fontsize=11, color="#595959")

side_axis = ax.get_yaxis_transform()
nudge = {("importer", "ZAF"): -0.1, ("importer", "AUS"): 0.1}
where = {("ship", "AUS"): "below", ("importer", "AUS"): "below",
         ("importer", "BRA"): "below"}
lanes = [("exporter", 1.0, EXPORTER, EXPORTER_INK, "Exporter's\nown figure"),
         ("ship", 1.95, SHIP, SHIP_INK, "Ship\ntracking"),
         ("importer", 2.7, IMPORTER, IMPORTER_INK, "Importers'\ncustoms")]
for record, y, fill, ink, label in lanes:
    ax.plot([0, 3.6], [y, y], color="#E3E8EC", linewidth=1.5, zorder=1)
    ax.text(-0.03, y, label, transform=side_axis, ha="right", va="center",
            fontsize=11, fontweight="bold", color=ink, linespacing=1.1)
    shown = noise[noise[record].notna()]
    for i in range(len(shown)):
        x = float(shown[record].iloc[i])
        code = shown["country"].iloc[i]
        # adjust for dots too close together
        dot_y = y + nudge.get((record, code), 0)
        place = where.get((record, code), "above")
        ax.scatter([x], [dot_y], s=95, facecolor=fill, edgecolor="white",
                   linewidth=1.4, zorder=3)
        if place == "below":
            ax.text(x, dot_y + 0.17, NAMES[code], ha="center", va="top",
                    fontsize=9.5, color=NAVY)
        else:
            lift = 0.36 if place == "higher" else 0.17
            ax.text(x, dot_y - lift, NAMES[code], ha="center", va="bottom",
                    fontsize=9.5, color=NAVY)
missing = noise[noise["exporter"].isna()]
ax.text(3.58, 1.0, "No valid estimate:\n" + "  ".join(
    NAMES[c] for c in missing["country"]), ha="right", va="center",
    fontsize=9.5, style="italic", color="#595959")
fig.savefig(CHARTS / "noise_real_estimates.png", facecolor="white")
plt.close(fig)
