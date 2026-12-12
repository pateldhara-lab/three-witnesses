"""
Q3 nowcast: Processed/side_by_side.csv and Liberia's delay file ->
Charts/Q3 Nowcast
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
LIBERIA_DELAY = ROOT / "Data" / "Export" / "Liberia" / "liberia_delay.csv"
OUT = ROOT / "Charts" / "Q3 Nowcast"

COUNTRIES = ["AUS", "BRA", "ZAF", "PER", "LBR"]
NAMES = {"AUS": "Australia", "BRA": "Brazil", "ZAF": "South Africa",
         "PER": "Peru", "LBR": "Liberia"}

# Days after month end until the exporter's tonnage is out (the usual delay,
# not one per month). Brazil: ComexStat by the 5th working day. Australia:
# Pilbara Ports release mid next month. South Africa: SARS on the last
# working day of next month. Peru: BCRP weekly note about 6 weeks on.
# Liberia gets measured from the bank's posting dates
PUBLICATION_DAYS = {"BRA": 7, "AUS": 15, "ZAF": 30, "PER": 42}
SHIP_DAYS = 10  # PortWatch weekly update covers the month

TEST_START = "2022-01-01"
SECOND_HALF = "2024-01-01"  # halves are 2022-23 and 2024-26
RATIO_MONTHS = 12  # one full seasonal cycle
MIN_MONTHS = 6  # months with both records out of the 12
BLOCK = 6  # months per block (same as the TC bootstrap)
REPEATS = 500
BAR = 10  # skill score needed in both halves

YELLOW, GREY, NAVY = "#FFD347", "#9AA5B1", "#0E2841"

# Fun with Fonts
installed = {f.name for f in font_manager.fontManager.ttflist}
for name in ["Aptos", "Inter", "Liberation Sans", "DejaVu Sans"]:
    if name in installed:
        plt.rcParams["font.family"] = name
        break


side = pd.read_csv(TABLE)
months = sorted(side["month"].unique())

delay = pd.read_csv(LIBERIA_DELAY)
delay = delay[delay["issue"] >= "2019-01"]
PUBLICATION_DAYS["LBR"] = int(delay["days_after_month_end"].median())  # 88

# three estimates of each month's exporter tonnage
# when the ships for month t land, the newest exporter month out is t - h
rows = []
for code in COUNTRIES:
    block = side[side["country"] == code].set_index("month").reindex(months)
    exporter = block["exporter_t"].tolist()
    ship = block["ship_t"].tolist()
    lead = PUBLICATION_DAYS[code] - SHIP_DAYS
    h = max(1, int(np.ceil(lead / 30)))

    for i in range(max(12, h + RATIO_MONTHS - 1), len(months)):
        # ratio of sums (exporter / ship) over the 12 months ending at t - h
        # months with both records only
        exporter_sum, ship_sum, used = 0, 0, 0
        for j in range(i - h - RATIO_MONTHS + 1, i - h + 1):
            if pd.notna(exporter[j]) and pd.notna(ship[j]) and ship[j] > 0:
                exporter_sum = exporter_sum + exporter[j]
                ship_sum = ship_sum + ship[j]
                used = used + 1
        if used >= MIN_MONTHS and pd.notna(ship[i]):
            ship_ratio = ship[i] * exporter_sum / ship_sum
        else:
            ship_ratio = np.nan
        rows.append({"country": code, "month": months[i], "h": h,
                     "lead_days": lead, "actual": exporter[i],
                     "seasonal_naive": exporter[i - 12],
                     "naive": exporter[i - h], "ship_ratio": ship_ratio})

estimates = pd.DataFrame(rows).dropna()
estimates = estimates[estimates["actual"] > 0]
for name in ["seasonal_naive", "naive", "ship_ratio"]:
    estimates[name + "_ape"] = ((estimates[name] - estimates["actual"]).abs()
                                / estimates["actual"])


# Skill score against the reference estimate
# The reference is the naive estimate with the lower MAPE on the same months
def block_skill(part, reference):
    """Skill score of ships over one reference, with a 90% block bootstrap."""
    ship_ape = part["ship_ratio_ape"].to_numpy()
    reference_ape = part[reference + "_ape"].to_numpy()
    skill = 100 * (1 - ship_ape.mean() / reference_ape.mean())
    n = len(ship_ape)
    draws = []
    for i in range(REPEATS):
        picked = []
        while len(picked) < n:
            start = rng.integers(0, n - BLOCK + 1)
            picked = picked + list(range(start, start + BLOCK))
        picked = np.array(picked[:n])
        draws.append(100 * (1 - ship_ape[picked].mean()
                            / reference_ape[picked].mean()))
    low, high = np.percentile(draws, [5, 95])
    return skill, low, high


# one row per exporter, the three periods side by side. Same order of
# periods inside the loop as before so the bootstrap draws don't move
rng = np.random.default_rng(20261201)
table = []
for code in COUNTRIES:
    mine = estimates[estimates["country"] == code]
    test = mine[mine["month"] >= TEST_START]
    row = {"country": code, "lead_days": mine["lead_days"].iloc[0],
           "h": mine["h"].iloc[0]}
    periods = [("2022_23", test[test["month"] < SECOND_HALF]),
               ("2024_26", test[test["month"] >= SECOND_HALF]),
               ("2022_26", test)]
    for label, part in periods:
        if part["seasonal_naive_ape"].mean() < part["naive_ape"].mean():
            reference = "seasonal_naive"
        else:
            reference = "naive"
        skill, low, high = block_skill(part, reference)
        row["skill_" + label] = skill
        row["low_" + label] = low
        row["high_" + label] = high
    # MAPE and reference over the whole test window, as in the table
    row["reference"] = reference
    row["mape_ship_ratio"] = 100 * test["ship_ratio_ape"].mean()
    row["mape_reference"] = 100 * test[reference + "_ape"].mean()
    table.append(row)

table = pd.DataFrame(table).set_index("country").round(1)
OUT.mkdir(parents=True, exist_ok=True)
table.to_csv(OUT / "q3_results_by_exporter.csv")
print(table.to_string())
print(f"wrote {len(table)} rows to {OUT / 'q3_results_by_exporter.csv'}")

both = (table["skill_2022_23"] >= BAR) & (table["skill_2024_26"] >= BAR)
print("skill score of %d or more in both halves:" % BAR,
      ", ".join(c for c in COUNTRIES if both[c]))
clear = (table["low_2022_23"] > 0) & (table["low_2024_26"] > 0)
print("interval above zero in both halves:",
      ", ".join(c for c in COUNTRIES if clear[c]))

# The lead time chart / fastest publisher on top
by_delay = sorted(COUNTRIES, key=lambda c: PUBLICATION_DAYS[c])
fig, ax = plt.subplots(figsize=(7.6, 2.8), dpi=250)
for i in range(len(by_delay)):
    code = by_delay[i]
    y = len(by_delay) - 1 - i
    days = PUBLICATION_DAYS[code]
    lead = days - SHIP_DAYS
    ax.barh(y, lead, left=SHIP_DAYS, height=0.4,
            color=NAVY if lead > 0 else "#B0B8C1")
    ax.scatter([days], [y], s=45, color="white", edgecolor=NAVY,
               linewidth=1.5, zorder=3)
    if lead > 0:
        label = "%d days" % lead
    else:
        label = "exporter first (%d)" % lead
    ax.text(max(days, SHIP_DAYS) + 2.5, y, label, va="center", fontsize=9,
            color="#5F6B76")

    row = table.loc[code]
    shown = [int(np.floor(row[k] + 0.5))
             for k in ["skill_2022_26", "low_2022_26", "high_2022_26"]]
    clear = row["low_2022_26"] > 0
    ax.text(1.04, y, "%d  (%d to %d)" % (shown[0], shown[1], shown[2]),
            transform=ax.get_yaxis_transform(), va="center", fontsize=10,
            color=NAVY if clear else "#5F6B76",
            fontweight="bold" if clear else "normal")
ax.axvline(SHIP_DAYS, color="#D98E04", linewidth=2.5)
ax.text(SHIP_DAYS + 1.5, len(by_delay) - 0.45, "Ship Record out (day 10)",
        fontsize=8.5, color="#D98E04", fontweight="bold")
ax.text(1.04, len(by_delay) - 0.45, "Skill score, 2022-26 (90% interval)",
        transform=ax.get_yaxis_transform(), fontsize=8.5, color=NAVY,
        fontweight="bold")
ax.set_yticks(range(len(by_delay)))
ax.set_yticklabels([NAMES[c] for c in reversed(by_delay)], fontsize=10)
ax.tick_params(axis="y", length=0)
ax.set_xlim(0, 110)
ax.set_xticks([0, 10, 30, 60, 90])
ax.set_ylim(-0.6, len(by_delay) - 0.2)
ax.set_xlabel("Days after the month ends", fontsize=10, color="#595959")
ax.grid(axis="x", color="#E3E8EC", linewidth=0.8)
ax.set_axisbelow(True)
for edge in ["top", "right", "left"]:
    ax.spines[edge].set_visible(False)
fig.tight_layout()
fig.subplots_adjust(right=0.66)
fig.savefig(OUT / "q3_lead_time.png", facecolor="white")
plt.close(fig)
