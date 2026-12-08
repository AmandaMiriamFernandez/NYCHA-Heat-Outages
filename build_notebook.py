"""Builds analysis.ipynb for the NYCHA FOIL LS-2025-1421613 heat outage data."""
import sys
import nbformat as nbf

md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
cells = []

cells.append(md("""# NYCHA heat outages, 2020–2025
**Source:** NYCHA FOIL request LS-2025-1421613, production dated Sep 9, 2026 (7 PDFs).
The PDFs were converted to CSV with `extract_foil.py`; row counts match the PDFs exactly.

**Each row is one NYCHA work order** for a building-wide heat (or hot-water) outage.

Run the cells top to bottom (**Kernel → Restart & Run All**). Outputs are saved to `output/`."""))

cells.append(code("""import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)

DATA = Path("data/ALL_SEASONS_heat_outages.csv")
OUT = Path("output"); OUT.mkdir(exist_ok=True)

# Chart style: one blue for single-series charts, quiet axes
BLUE, ORANGE, INK, MUTED = "#257de0", "#f47230", "#191919", "#666666"
plt.rcParams.update({
    "figure.figsize": (9, 4.5), "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6", "axes.axisbelow": True,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "font.size": 11,
})"""))

cells.append(md("""## 1. Load and clean
**Duplicates:** NYCHA's sixth file (`Set6_2026Oct_2025Nov`) repeats every work order from the 2024–25 file,
then adds Aug–Nov 2025. We keep each work order once (the Set 6 copy, the latest)."""))

cells.append(code("""raw = pd.read_csv(DATA, dtype=str)
print(f"{len(raw):,} rows in the combined file, {raw['Work Order #'].nunique():,} unique work orders")

df = (raw.sort_values("Source File")
         .drop_duplicates("Work Order #", keep="last")
         .copy())

df["created"] = pd.to_datetime(df["Created On"], format="mixed")
df["closed"] = pd.to_datetime(df["Restored On / Ticket Closed on"], format="mixed")
df["hours_to_close"] = (df["closed"] - df["created"]).dt.total_seconds() / 3600
df["units"] = pd.to_numeric(df["# of Units in the Building"])

# Heat season runs Oct–May. Label each outage with the season it falls in (e.g. "2023-24").
yr, mo = df["created"].dt.year, df["created"].dt.month
start = yr.where(mo >= 7, yr - 1)
df["season"] = start.astype(str) + "-" + (start + 1).astype(str).str[2:]

# NYCHA spells some development names differently across files ("RANDALL AVENUE- BALCOM AVENUE" vs
# "RANDALL AVENUE-BALCOM AVENUE"), and long names can be cut off in the PDFs. The development number
# (TDS #, the part of "Building #" before the dot) is reliable, so use the most common name per number.
df["tds"] = df["Building #"].str.split(".").str[0]
df["Development"] = df.groupby("tds")["Development"].transform(lambda s: s.value_counts().index[0])

boroughs = {"BK": "Brooklyn", "BX": "Bronx", "MN": "Manhattan", "QS": "Queens", "SI": "Staten Island"}
df["borough_name"] = df["Borough"].map(boroughs)

print(f"{len(df):,} unique outages after removing repeats")
df["Problem Code"].value_counts()"""))

cells.append(code("""# Most of the analysis looks at no-heat outages only (hot-water outages are a small separate set)
heat = df[df["Problem Code"] == "NOHEAT"].copy()
print(f"{len(heat):,} no-heat outages, {heat['created'].min():%b %d, %Y} to {heat['created'].max():%b %d, %Y}")
heat.head()"""))

cells.append(md("""## 2. Outages by season
⚠️ **2025-26 is incomplete.** It only covers Oct–Nov 2025, so don't compare it to full seasons.

`apartment_outages` adds up apartments in each affected building, **counting a building again every time it loses heat**.
It measures apartment-outages, not unique households."""))

cells.append(code("""by_season = heat.groupby("season").agg(
    outages=("Work Order #", "size"),
    buildings=("Building #", lambda s: s.nunique()),
    apartment_outages=("units", "sum"),
)
by_season"""))

cells.append(md("""### Work orders vs. incidents
NYCHA opens **one work order per building**, so one failure that knocks out heat in 20 buildings of a development
shows up as 20 rows. Here we group work orders opened **in the same development within the same minute** into one
**incident**. Use *work orders* for "buildings that lost heat" and *incidents* for "separate breakdowns"."""))

cells.append(code("""heat["incident_id"] = heat.groupby(["Development", heat["created"].dt.floor("min")]).ngroup()
incidents = heat.groupby("incident_id").agg(
    season=("season", "first"), development=("Development", "first"), borough=("borough_name", "first"),
    reported=("created", "min"), closed=("closed", "max"),
    buildings=("Building #", "nunique"), units=("units", "sum"))
incidents["hours_to_close"] = (incidents["closed"] - incidents["reported"]).dt.total_seconds() / 3600

by_season["incidents"] = incidents.groupby("season").size()
print(f"{len(heat):,} work orders = {len(incidents):,} incidents; "
      f"{(incidents['buildings'] > 1).sum():,} incidents hit more than one building, "
      f"the largest hit {incidents['buildings'].max()}")
by_season"""))

cells.append(code("""full = by_season.drop(index="2025-26", errors="ignore")
ax = full["outages"].plot.bar(color=BLUE, width=0.6, rot=0)
ax.set_title("No-heat outages per heat season")
ax.set_xlabel(""); ax.set_ylabel("Work orders")
for p in ax.patches:
    ax.annotate(f"{p.get_height():.0f}", (p.get_x() + p.get_width() / 2, p.get_height()),
                ha="center", va="bottom", fontsize=10, color=INK)
plt.figtext(0.01, -0.02, "Source: NYCHA FOIL LS-2025-1421613. Full Oct–May seasons only.", fontsize=9, color=MUTED)
plt.tight_layout(); plt.savefig(OUT / "outages_per_season.png", dpi=200, bbox_inches="tight"); plt.show()"""))

cells.append(md("## 3. When in the season do outages happen?"))

cells.append(code("""month_order = [10, 11, 12, 1, 2, 3, 4, 5]
names = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May"]
full_seasons = heat[heat["season"] != "2025-26"]
by_month = full_seasons["created"].dt.month.value_counts().reindex(month_order, fill_value=0)
by_month.index = names

ax = by_month.plot.bar(color=BLUE, width=0.6, rot=0)
ax.set_title("No-heat outages by month, 2020-21 to 2024-25 combined")
ax.set_xlabel(""); ax.set_ylabel("Work orders")
plt.tight_layout(); plt.savefig(OUT / "outages_by_month.png", dpi=200, bbox_inches="tight"); plt.show()
by_month"""))

cells.append(md("""## 4. ⚠️ How long were people without heat? Read with care
The end-time column is **"Restored On / Ticket Closed on"**, so it may be the restoration time **or** just when
the ticket was closed. We can't tell which from the data. Two things to know:

* The typical (median) time swings from about **10 hours** in some seasons to about **75 hours** in others.
  That is too big a jump to take at face value. It may reflect a change in how tickets were closed.
* Many buildings share the exact same close time. That is usually one incident across several buildings
  (see section 2), not a data error.

Until NYCHA explains the field, describe durations as **"time until NYCHA closed the ticket."**"""))

cells.append(code("""heat.groupby("season")["hours_to_close"].describe(percentiles=[0.5, 0.75, 0.9]).round(1)"""))

cells.append(code("""import numpy as np
bins = np.logspace(np.log10(0.5), np.log10(500), 40)
fig, ax = plt.subplots()
ax.hist(incidents["hours_to_close"], bins=bins, color=BLUE)
ax.set_xscale("log")
ax.set_xticks([1, 3, 6, 12, 24, 48, 72, 168, 336]); ax.set_xticklabels(["1h", "3h", "6h", "12h", "1d", "2d", "3d", "1wk", "2wk"])
ax.set_title("Time from report to ticket close, per incident")
ax.set_xlabel("Hours (log scale)"); ax.set_ylabel("Incidents")
plt.figtext(0.01, -0.02, "Source: NYCHA FOIL LS-2025-1421613. End time is 'Restored On / Ticket Closed on'.", fontsize=9, color=MUTED)
plt.tight_layout(); plt.savefig(OUT / "hours_to_close.png", dpi=200, bbox_inches="tight"); plt.show()

print(f"{(incidents['hours_to_close'] > 24).mean():.0%} of incidents took more than a day to close, "
      f"{(incidents['hours_to_close'] > 168).mean():.0%} more than a week")"""))

cells.append(md("""### The two clusters: real repairs vs. office-hours closings
The chart above has two separate humps: a few hours, and roughly 3–10 days, with almost nothing around 2 days.
The table below shows **what hour tickets were closed**. Short tickets close around the clock, including overnight,
which is what real restorations look like. Long tickets close almost only on **weekdays during office hours**.
That suggests many long "outages" measure when someone closed the ticket, not when heat came back."""))

cells.append(code("""heat["long_ticket"] = heat["hours_to_close"] > 36
hour_table = pd.crosstab(heat["long_ticket"].map({False: "Closed within 36h", True: "Open 36h+"}),
                         heat["closed"].dt.hour)
display(hour_table)

overnight = heat["closed"].dt.hour.isin([0, 1, 2, 3, 4, 5, 6, 7, 8])
weekend = heat["closed"].dt.dayofweek >= 5
print(heat.groupby("long_ticket").apply(lambda g: pd.Series({
    "tickets": len(g),
    "closed overnight (midnight-9am)": f"{overnight[g.index].mean():.0%}",
    "closed on a weekend": f"{weekend[g.index].mean():.0%}"}), include_groups=False))"""))

cells.append(md("""**Question for NYCHA:** is "Restored On / Ticket Closed on" the time heat came back? Is there a separate
restoration timestamp? Why are 2021-22 and 2023-24 so much longer?"""))

cells.append(md("## 5. Where: boroughs and developments"))

cells.append(code("""by_borough = heat.groupby("borough_name").agg(
    outages=("Work Order #", "size"),
    developments=("Development", "nunique"),
    apartment_outages=("units", "sum"),
).sort_values("outages", ascending=False)
by_borough"""))

cells.append(code("""by_dev = heat.groupby(["Development", "borough_name"]).agg(
    outages=("Work Order #", "size"),
    buildings=("Building #", "nunique"),
    seasons_with_outages=("season", "nunique"),
    apartment_outages=("units", "sum"),
).sort_values("outages", ascending=False).reset_index()
by_dev.head(15)"""))

cells.append(code("""top = by_dev.head(15).iloc[::-1]
ax = plt.figure(figsize=(9, 6)).gca()
ax.barh(top["Development"].str.title() + " (" + top["borough_name"] + ")", top["outages"], color=BLUE, height=0.6)
ax.grid(axis="x", color="#e6e6e6"); ax.grid(axis="y", visible=False)
ax.set_title("Developments with the most no-heat outages, Oct 2020 – Nov 2025")
ax.set_xlabel("Work orders")
plt.tight_layout(); plt.savefig(OUT / "top_developments.png", dpi=200, bbox_inches="tight"); plt.show()"""))

cells.append(md("""**Caveat:** developments with more buildings will naturally have more outages.
`outages_per_building` below is a fairer comparison."""))

cells.append(code("""by_dev["outages_per_building"] = (by_dev["outages"] / by_dev["buildings"]).round(1)
by_dev[by_dev["outages"] >= 20].sort_values("outages_per_building", ascending=False).head(15)"""))

cells.append(md("## 6. Repeat buildings: the same building losing heat again and again"))

cells.append(code("""repeat = (heat.groupby(["Development", "Building #", "borough_name"])
              .agg(outages=("Work Order #", "size"),
                   seasons=("season", "nunique"),
                   units=("units", "max"),
                   first=("created", "min"), last=("created", "max"))
              .sort_values("outages", ascending=False).reset_index())
print(f"{(repeat['outages'] >= 5).sum()} buildings lost heat 5+ times; "
      f"{(repeat['outages'] >= 10).sum()} lost it 10+ times")
repeat.head(15)"""))

cells.append(md("## 7. Why: probable causes"))

cells.append(code("""# NYCHA's wording for the same cause changed over time; group them into broad categories
def cause_group(c):
    c = str(c).lower()
    if "steam stop" in c: return "Steam stop / valve"
    if "riser" in c: return "Riser (pipe)"
    if "supply line" in c or "steam supply" in c: return "Steam supply line"
    if "condensate" in c: return "Condensate return"
    if "boiler" in c or "burner" in c: return "Boiler / burner"
    if "electrical" in c: return "Electrical"
    if c in ("", "nan"): return "Not recorded"
    return "Other"

heat["cause_group"] = heat["Probable Cause"].map(cause_group)
cause_by_season = pd.crosstab(heat["cause_group"], heat["season"], margins=True, margins_name="Total")
cause_by_season.sort_values("Total", ascending=False)"""))

cells.append(md("## 8. Save cleaned data and tables"))

cells.append(code("""cols = ["Work Order #", "incident_id", "season", "created", "closed", "hours_to_close", "borough_name",
        "Development", "Building #", "units", "Probable Cause", "cause_group", "Resolution Code",
        "Work Order Description", "ZZSRNUM", "Source File"]
heat[cols].to_csv(OUT / "no_heat_outages_clean.csv", index=False)
by_season.to_csv(OUT / "by_season.csv")
by_borough.to_csv(OUT / "by_borough.csv")
by_dev.to_csv(OUT / "by_development.csv", index=False)
repeat.to_csv(OUT / "repeat_buildings.csv", index=False)
incidents.to_csv(OUT / "incidents.csv")
print("Saved to", OUT.resolve())
sorted(p.name for p in OUT.iterdir())"""))

cells.append(md("""## 9. Map of repeat buildings
Matches each building to NYC Open Data's **NYCHA Residential Addresses** (dataset `3ub5-4ph8`, saved in
`data/reference/`) using the development number and building number, then builds an interactive map.
Open `output/outage_map.html` in a browser. About 10% of outages are in developments missing from the city's
current list (likely moved to private management). They're listed in `output/buildings_not_mapped.csv`."""))

cells.append(code("""%run make_map.py
pd.read_csv(OUT / "buildings_mapped.csv").head(10)"""))

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbf.write(nb, sys.argv[1])
print("wrote", sys.argv[1])
