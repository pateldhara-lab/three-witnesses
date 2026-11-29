"""
EDA 1, data and processing: Processed tables -> Charts/ PNG and CSV
Brazil in Jan 2021 / coverage / first look + usual ratio drift
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "Processed"
BY_SOURCE = PROCESSED / "by_source"
CHARTS = ROOT / "Charts"
CHARTS.mkdir(exist_ok=True)

COUNTRIES = ["AUS", "BRA", "ZAF", "PER", "LBR"]
NAMES = {"AUS": "Australia", "BRA": "Brazil", "ZAF": "South Africa",
         "PER": "Peru", "LBR": "Liberia"}
WINDOW = ("2019-01-01", "2024-12-01")
FIT_QUARTERS = 16 # 2019 to 2022 
SHUFFLES = 20000

# Palette 
SHIP, SHIP_INK = "#FFD347", "#8F6D00"
IMPORTER, IMPORTER_INK = "#84E291", "#1F852E"
EXPORTER, EXPORTER_INK = "#5A97E0", "#2773CE"
NAVY, MUTED, TINT = "#0E2841", "#5F6B76", "#FFF6D6"

side = pd.read_csv(PROCESSED / "side_by_side.csv")
side["month"] = pd.to_datetime(side["month"])
total_months = len(side)
coverage_all = pd.read_csv(PROCESSED / "coverage_by_year.csv")


# Bra Jan 2021 -> the clean files to one row
def total_for(name, **keep):
    data = pd.read_csv(BY_SOURCE / (name + ".csv"))
    data = data[(data["exporter"] == "BRA") & (data["month"] == "2021-01-01")]
    for column in keep:
        data = data[data[column] == keep[column]]
    return data["tonnes"].sum(), len(data)


case = side[(side["country"] == "BRA") & (side["month"] == "2021-01-01")]
case = case.iloc[0]
brazil_rows = [
    ("brazil_exporter", "to China", total_for("brazil_exporter",
                                               counterparty="CHN")),
    ("china_importer", "China", total_for("china_importer")),
    ("eu_importer", "EU27", total_for("eu_importer")),
    ("portwatch_ship", "Itaqui", total_for("portwatch_ship", port="port506"))]
table = pd.DataFrame([{"source": s, "what": w, "tonnes_mt": t[0] / 1e6,
                       "rows": t[1]} for s, w, t in brazil_rows])
table.round(2).to_csv(CHARTS / "brazil_jan_2021.csv", index=False)
print(table.round(2).to_string())
print("side-by-side row:", round(case["exporter_t"] / 1e6, 2),
      round(case["ship_t"] / 1e6, 2), round(case["china_raw_t"] / 1e6, 2),
      round(case["eu_raw_t"] / 1e6, 2), case["lag_china"], case["lag_eu"],
      round(case["importer_aligned_total_t"] / 1e6, 2))


# how much of the exporter's tonnes each record covers
coverage = coverage_all[coverage_all["year"].between(2019, 2024)]
summary = []
for code in COUNTRIES:
    block = coverage[coverage["country"] == code]
    weight = block["exporter_t"]
    summary.append({
        "country": code,
        "importers_pct": (block["importer_cover_raw_pct"] * weight).sum()
        / weight[block["importer_cover_raw_pct"].notna()].sum(),
        "ships_pct": (block["ship_cover_pct"] * weight).sum() / weight.sum(),
        "exporter_mt_a_year": weight.mean() / 1e6})
summary = pd.DataFrame(summary)
summary.round(1).to_csv(CHARTS / "coverage_summary.csv", index=False)
print(summary.round(1).to_string())


# two first-look charts (Presentation 1)
# matplotlib font 
first_three = ["BRA", "PER", "ZAF"]
colors = {"BRA": "#0E2841", "PER": "#A02B93", "ZAF": "#E97132"}
markers = {"BRA": "o", "PER": "^", "ZAF": "s"}

# China against the exporter / one row per country and lag (0 to 3 months)
fit = pd.read_csv(PROCESSED / "lag_fit.csv")
fit = fit[(fit["importer"] == "CHN") & (fit["country"].isin(first_three))]
levels = fit.pivot(index="lag", columns="country", values="corr_levels")
levels = levels[first_three].round(2)
levels.to_csv(CHARTS / "first_look_lag_levels.csv")
print(levels.to_string())

# ship tonnes as a share of the exporter's 
first = coverage_all[coverage_all["country"].isin(first_three)]
first = first[first["year"].between(2019, 2025)]
share = first.pivot(index="year", columns="country",
                    values="ship_cover_pct")[first_three].round(0)
share.to_csv(CHARTS / "first_look_ship_share.csv")
print(share.to_string())

fig, ax = plt.subplots(figsize=(5.2, 3.0))
for code in first_three:
    ax.plot(levels.index, levels[code], color=colors[code],
            marker=markers[code], lw=1.8, label=NAMES[code])
ax.set_ylim(0, 1)
ax.set_xticks(range(4))
ax.set_xlabel("months China's figures are moved back")
ax.set_ylabel("correlation")
ax.set_title("China's record against the exporter's, by lag\n"
             "correlation of monthly levels, Jan 2019 to Sep 2024",
             fontsize=9, loc="left")
ax.legend(frameon=False, ncol=3, loc="lower center",
          bbox_to_anchor=(0.5, -0.4))
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(CHARTS / "first_look_lag_levels.png", dpi=200,
            bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(5.2, 3.0))
for code in first_three:
    ax.plot(share.index, share[code], color=colors[code],
            marker=markers[code], lw=1.8, label=NAMES[code])
ax.set_ylim(60, 120)
ax.set_xlabel("year")
ax.set_ylabel("% of exporter's tonnes")
ax.set_title("Ships against the exporter's own count, by year\n"
             "ship total as % of exporter's tonnes, 2026 left out",
             fontsize=9, loc="left")
ax.legend(frameon=False, ncol=3, loc="lower center",
          bbox_to_anchor=(0.5, -0.4))
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(CHARTS / "first_look_ship_share.png", dpi=200,
            bbox_inches="tight")
plt.close(fig)


# usual ratio of ships and importers to the exporter (Presentation 2) with random font bc why not 
installed = {f.name for f in font_manager.fontManager.ttflist}
for name in ["Aptos", "Inter", "Liberation Sans", "DejaVu Sans"]:
    if name in installed:
        plt.rcParams["font.family"] = name
        break

months = pd.date_range("2019-01-01", "2024-12-01", freq="MS")


def shuffle_p_value(fit_part, test_part):
    """How often a random split of the same quarters moves the median ratio
    as much as the real split"""
    rng = np.random.default_rng(5500)
    pooled = np.concatenate([fit_part, test_part])
    move = abs(np.median(test_part) / np.median(fit_part) - 1)
    count = 0
    for i in range(SHUFFLES):
        shuffled = rng.permutation(pooled)
        new_fit = shuffled[:len(fit_part)]
        new_test = shuffled[len(fit_part):]
        if abs(np.median(new_test) / np.median(new_fit) - 1) >= move:
            count = count + 1
    return (count + 1) / (SHUFFLES + 1)


rows = []
for code in COUNTRIES:
    block = side[side["country"] == code].set_index("month").reindex(months)
    exporter = block["exporter_t"].to_numpy()
    ship = block["ship_t"].to_numpy()
    importer = block["importer_aligned_total_t"].to_numpy()

    # months into quarters -> blank unless all 3 months are there
    exporter_q, ship_q, importer_q = [], [], []
    for q in range(len(exporter) // 3):
        exporter_q.append(exporter[q * 3:q * 3 + 3].sum())
        ship_q.append(ship[q * 3:q * 3 + 3].sum())
        importer_q.append(importer[q * 3:q * 3 + 3].sum())
    ship_ratio = np.array(ship_q) / np.array(exporter_q)
    importer_ratio = np.array(importer_q) / np.array(exporter_q)

    both = ~np.isnan(ship_ratio) & ~np.isnan(importer_ratio)
    quarter = np.arange(len(ship_ratio))
    fit = both & (quarter < FIT_QUARTERS)
    test = both & (quarter >= FIT_QUARTERS)
    for record, ratio in [("ship", ship_ratio), ("importer", importer_ratio)]:
        fit_median, test_median = np.median(ratio[fit]), np.median(ratio[test])
        rows.append({"country": code, "record": record,
                     "fit_quarters": fit.sum(), "test_quarters": test.sum(),
                     "usual_2019_22": fit_median, "usual_2023_24": test_median,
                     "move_pct": 100 * (test_median / fit_median - 1),
                     "p_value": shuffle_p_value(ratio[fit], ratio[test])})
usual = pd.DataFrame(rows)
usual.round(4).to_csv(CHARTS / "usual_ratio_table.csv", index=False)
print(usual.round(3).to_string())

fig = plt.figure(figsize=(7.7, 4.15), dpi=250)
ax = fig.add_axes([0.31, 0.075, 0.47, 0.84])
ax.set_xlim(0.6, 1.6)
ax.set_ylim(5, 0)
for edge in ["top", "right", "left"]:
    ax.spines[edge].set_visible(False)
ax.spines["bottom"].set_color("#9AA5AE")
ax.set_yticks([])
ax.set_xticks([0.6, 0.8, 1.0, 1.2, 1.4, 1.6])
ax.tick_params(axis="x", labelsize=11, colors=MUTED, length=0)
ax.set_axisbelow(True)
ax.grid(axis="x", color="#E3E8EC", linewidth=0.8)
ax.axvline(1.0, color="#9AA5AE", linewidth=1.3, linestyle="--", zorder=1)
ax.text(1.0, -0.12, "exporter = 1.0", ha="center", va="bottom", fontsize=10.5,
        fontweight="bold", color=MUTED)

side_axis = ax.get_yaxis_transform()    # x as a share of the plot, y as data
for i in range(len(COUNTRIES)):
    code = COUNTRIES[i]
    if i > 0:
        ax.plot([-0.64, 1.30], [i, i], color="#D5DBE0", linewidth=0.8,
                transform=side_axis, clip_on=False)
    ax.text(-0.64, i + 0.5, NAMES[code], transform=side_axis, ha="left",
            va="center", fontsize=12, fontweight="bold", color=NAVY)
    for record, lane, fill, ink, label in [
            ("ship", 0.27, SHIP, SHIP_INK, "Ships"),
            ("importer", 0.73, IMPORTER, IMPORTER_INK, "Importers")]:
        row = usual[(usual["country"] == code) & (usual["record"] == record)]
        before = float(row["usual_2019_22"].iloc[0])
        after = float(row["usual_2023_24"].iloc[0])
        real = float(row["p_value"].iloc[0]) < 0.05    # a move beyond luck
        y = i + lane
        if real:
            ax.add_patch(Rectangle((-0.30, y - 0.17), 1.60, 0.34,
                                   transform=side_axis, color=TINT,
                                   clip_on=False, zorder=0))
        ax.text(-0.27, y, label, transform=side_axis, ha="left", va="center",
                fontsize=10.5, fontweight="bold", color=ink)
        if round(after, 2) != round(before, 2):
            ax.plot([before, after], [y, y], color=ink, linewidth=2.4,
                    zorder=2)
        ax.scatter([before], [y], s=62, facecolor="white", edgecolor=ink,
                   linewidth=1.7, zorder=3)
        ax.scatter([after], [y], s=62, facecolor=fill, edgecolor=ink,
                   linewidth=1.0, zorder=4)
        if real:
            ax.text(after + 0.03, y, "%+.0f%%" % (100 * (after / before - 1)),
                    ha="left", va="center", fontsize=11, fontweight="bold",
                    color=NAVY, zorder=5)
        if round(after, 2) != round(before, 2):
            text = "%.2f → %.2f" % (before, after)
        else:
            text = "%.2f" % after
        ax.text(1.30, y, text, transform=side_axis, ha="right", va="center",
                fontsize=11, fontweight="bold" if real else "normal",
                color=NAVY if real else "#595959")
fig.savefig(CHARTS / "usual_ratio_level_drift.png", facecolor="white")
plt.close(fig)


# Report 2 / Figure C1 (the four pipeline steps with the row counts)
# adjusting for text size
plt.rcParams.update({"font.size": 8, "axes.edgecolor": "#B0B7BE",
                     "axes.linewidth": 0.6, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.labelcolor": MUTED})
LIGHT = "#F1F4F6"


def box(ax, x, y, width, height, fill, edge="none", dashed=False):
    """One rounded box on an axis that runs from 0 to 1."""
    ax.add_patch(FancyBboxPatch((x, y), width, height,
                                boxstyle="round,pad=0,rounding_size=0.01",
                                fc=fill, ec=edge, lw=0.8,
                                ls="--" if dashed else "-"))


def load_clean(name):
    """One clean file as text, with a flag for the 2019 to 2024 window."""
    data = pd.read_csv(BY_SOURCE / (name + ".csv"), dtype=str,
                       keep_default_na=False)
    data["in_window"] = (data["month"] >= WINDOW[0]) \
        & (data["month"] <= WINDOW[1])
    return data


# Rows only for 5 exporters / the importer files hold a few more
exporter_rows = pd.concat([load_clean(name) for name in [
    "brazil_exporter", "south_africa_exporter", "peru_exporter",
    "liberia_exporter", "australia_exporter"]])
importer_rows = pd.concat([load_clean("china_importer"),
                           load_clean("eu_importer")])
importer_rows = importer_rows[importer_rows["exporter"].isin(COUNTRIES)]
ship_rows = load_clean("portwatch_ship")
ship_rows = ship_rows[ship_rows["exporter"].isin(COUNTRIES)]

# Ports for ship total only the others are dropped in the link step
ports = pd.read_csv(ROOT / "Lookups" / "ports.csv", dtype=str,
                    keep_default_na=False)
total_ports = set(ports[(ports["in_country_ship_total"] == "yes")
                        & (ports["feeds_table_column"] == "ship_t")]["portid"])
ships_in_window = ship_rows[ship_rows["in_window"]]
exporter_total = len(exporter_rows)
exporter_outside = int((~exporter_rows["in_window"]).sum())
importer_total = len(importer_rows)
importer_outside = int((~importer_rows["in_window"]).sum())
ship_total = len(ship_rows)
ship_outside = int((~ship_rows["in_window"]).sum())
other_ports = int((~ships_in_window["port"].isin(total_ports)).sum())

# Figure C1 table for 2019 to 2024 window only
in_window = side[(side["month"] >= WINDOW[0]) & (side["month"] <= WINDOW[1])]
all_three = in_window[["exporter_t", "ship_t",
                       "importer_aligned_total_t"]].notna().all(axis=1)
print(exporter_total, exporter_outside, importer_total, importer_outside,
      ship_total, ship_outside, other_ports, len(in_window),
      int(all_three.sum()))

# number, name, script, colour, input, operations, output
steps = [
    ("Step 1", "Cleaning", "8 loader scripts", EXPORTER,
     "8 source files as\npublished (spreadsheets,\nCSV, API rows, PDF)",
     ["1  convert units to tonnes", "2  cut calendars into months",
      "3  match names to ISO\n    codes and port IDs"],
     "8 clean files\n(CSV, nine columns)"),
    ("Step 2", "Linking", "build script", IMPORTER,
     f"clean files, five exporters:\n{exporter_total:,} exporter, "
     f"{importer_total:,}\nimporter, {ship_total:,} ship rows",
     ["1  ingest the clean files",
      f"2  filter out rows outside\n    2019-2024 ({exporter_outside:,}, "
      f"{importer_outside}, {ship_outside})\n    and {other_ports} ship rows "
      "on\n    ports outside the totals",
      "3  sum destinations and\n    named ports"],
     "one value per country,\nmonth and record"),
    ("Step 3", "Coverage", "build script", SHIP,
     "monthly values of\nthe three records",
     ["1  divide importer total and\n    ship total by exporter\n    total, "
      "per country and year",
      "2  take the yearly range\n    of each share"],
     "coverage table\n(feeds the scale check)"),
    ("Step 4", "Lag", "build script", "#0B76A0",
     "monthly exporter and\nimporter values (China,\nEU27)",
     ["1  shift each importer series\n    back by 0 to 3 months",
      "2  keep the lag with the highest\n    correlation of yearly changes",
      "3  add aligned China and EU27"],
     f"side-by-side table:\n{len(in_window)} country-months,\n"
     f"{int(all_three.sum())} with all three")]

fig = plt.figure(figsize=(6.5, 2.7))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

# Column left edge, column width and the gap between columns
left, width, gap = 0.075, 0.222, 0.012
# Bottom edge and height of the four rows
rows = {"head": (0.858, 0.130), "in": (0.637, 0.193), "op": (0.234, 0.37),
        "out": (0.005, 0.193)}
for key, label in [("in", "Input"), ("op", "Operations"),
                   ("out", "Output")]:
    y, height = rows[key]
    ax.text(0.035, y + height / 2, label, rotation=90, ha="center",
            va="center", fontsize=7.5, fontweight="bold", color=MUTED)

for k in range(len(steps)):
    number, name, script, colour, step_in, operations, step_out = steps[k]
    x = left + k * (width + gap)

    # Header w/ step name and relevant script 
    y, height = rows["head"]
    box(ax, x, y, width, height, NAVY)
    ax.text(x + 0.012, y + height * 0.68, number + " · " + name,
            fontsize=8.5, fontweight="bold", color="white", va="center")
    ax.text(x + 0.012, y + height * 0.27, script, fontsize=6.8,
            color="#C9D3DD", va="center")
    ax.add_patch(plt.Rectangle((x, y), 0.006, height, fc=colour))

    # Input, operations and output boxes
    y, height = rows["in"]
    box(ax, x, y, width, height, LIGHT)
    ax.text(x + 0.01, y + height / 2, step_in, fontsize=6.7, color=NAVY,
            va="center", linespacing=1.35)
    y, height = rows["op"]
    box(ax, x, y, width, height, "white", edge="#9AA3AB")
    ax.text(x + 0.01, y + height - 0.02, "\n".join(operations),
            fontsize=6.7, color=NAVY, va="top", linespacing=1.4)
    y, height = rows["out"]
    box(ax, x, y, width, height, "#F6C6AD" if k == 3 else "#DCE6F0")
    ax.text(x + 0.01, y + height / 2, step_out, fontsize=6.9, color=NAVY,
            va="center", fontweight="bold", linespacing=1.35)

    # Arrows down the column and across to the next step
    for top, bottom in [(rows["in"][0], rows["op"][0] + rows["op"][1]),
                        (rows["op"][0], rows["out"][0] + rows["out"][1])]:
        ax.annotate("", xy=(x + width / 2, bottom + 0.002),
                    xytext=(x + width / 2, top - 0.002),
                    arrowprops=dict(arrowstyle="-|>", color="#9AA3AB",
                                    lw=0.8, mutation_scale=7))
    if k < 3:
        ax.annotate("", xy=(x + width + gap + 0.001, rows["head"][0] + 0.052),
                    xytext=(x + width - 0.001, rows["head"][0] + 0.052),
                    arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.0,
                                    mutation_scale=7))
fig.savefig(CHARTS / "report2_figC1_pipeline_steps.png", dpi=300)
plt.close(fig)
