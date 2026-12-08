"""Build the searchable heat and hot water outage database (database/index.html): one row per outage record.

Sources:
  - FOIL LS-2025-1421613 work orders (Oct 2020 - Nov 2025), cleaned in analysis.ipynb
  - NYCHA's outage site (my.nycha.info/Outages), collected daily by ~/nycha-outages

Run from this folder:  python3 make_database.py   ->  database/records.js
Re-run after the daily scraper update to add the newest outage-site records.
"""
import json
from datetime import datetime
from pathlib import Path

import re

import pandas as pd


def tidy(s):
    """Title case that keeps Roman numerals, state codes and street ordinals right (Riis II, NY, 102nd)."""
    s = str(s).title()
    s = re.sub(r"\b(Ii|Iii|Iv|Vi|Vii|Viii|Ix|Xi)\b", lambda m: m.group(0).upper(), s)
    s = re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), s)
    return re.sub(r"\bNy\b", "NY", s)

LIVE_CSV = Path.home() / "nycha-outages/data/nycha_master_dataset_20260215_162959.csv"
OUT = Path("database")

# Addresses for FOIL buildings, from the city's NYCHA address list
ref = pd.read_csv("data/reference/nycha_residential_addresses.csv", dtype=str)
ref["key"] = (pd.to_numeric(ref["TDS #"], errors="coerce").fillna(-1).astype(int).map("{:03d}".format) + "."
              + pd.to_numeric(ref["BUILDING #"], errors="coerce").fillna(-1).astype(int).map("{:02d}".format))
addr = ref.groupby("key")["ADDRESS"].agg(lambda a: " / ".join(sorted(set(a))[:2]))

o = pd.read_csv("output/no_heat_outages_clean.csv", dtype=str)
o["t"] = pd.to_datetime(o["created"], format="mixed")
key = lambda dev, t: re.sub(r"[^A-Z0-9]", "", str(dev).upper()) + "|" + t.strftime("%Y-%m-%d %H:%M")
foil = pd.DataFrame({
    "src": "FOIL work order",
    "start": o["t"].dt.strftime("%Y-%m-%d %H:%M"),
    "end": pd.to_datetime(o["closed"], errors="coerce").dt.strftime("%Y-%m-%d %H:%M"),
    "boro": o["borough_name"].str.title(),
    "dev": o["Development"].str.title(),
    "bldg": o["Building #"],
    "addr": o["Building #"].map(addr).fillna("").str.title(),
    "units": pd.to_numeric(o["units"], errors="coerce"),
    "service": "Heat",
    "scope": "Building",
    "cause": o["Probable Cause"].fillna(""),
    "ref": o["Work Order #"],
})

# ---- FOIL hot water work orders (Problem Code NOHOTWATER). analysis.ipynb keeps only NOHEAT, so add them here ----
raw = pd.read_csv("data/ALL_SEASONS_heat_outages.csv", dtype=str)
hw = raw[raw["Problem Code"] == "NOHOTWATER"].drop_duplicates("Work Order #").copy()
hw["t"] = pd.to_datetime(hw["Created On"], format="mixed")
tds = hw["Building #"].str.split(".").str[0]
# Use the same development names as the heat records (raw names are sometimes abbreviated)
dev_by_tds = o.assign(tds=o["Building #"].str.split(".").str[0]).groupby("tds")["Development"].first()
ref_dev = ref.assign(tds=ref["key"].str.split(".").str[0]).groupby("tds")["DEVELOPMENT"].first()
BORO = {"BX": "Bronx", "BK": "Brooklyn", "MN": "Manhattan", "QN": "Queens", "SI": "Staten Island"}
foil_hw = pd.DataFrame({
    "src": "FOIL work order",
    "start": hw["t"].dt.strftime("%Y-%m-%d %H:%M"),
    "end": pd.to_datetime(hw["Restored On / Ticket Closed on"], format="mixed", errors="coerce").dt.strftime("%Y-%m-%d %H:%M"),
    "boro": hw["Borough"].str.strip().map(BORO).fillna(hw["Borough"].str.title()),
    "dev": tds.map(dev_by_tds).fillna(tds.map(ref_dev)).fillna(hw["Development"]).str.title(),
    "bldg": hw["Building #"],
    "addr": hw["Building #"].map(addr).fillna("").str.title(),
    "units": pd.to_numeric(hw["# of Units in the Building"], errors="coerce"),
    "service": "Hot water",
    "scope": "Building",
    "cause": hw["Probable Cause"].fillna(""),
    "ref": hw["Work Order #"],
})
foil_t = pd.concat([o["t"], hw["t"]], ignore_index=True)
foil_dev = pd.concat([o["Development"], foil_hw["dev"]], ignore_index=True)
foil = pd.concat([foil, foil_hw], ignore_index=True)

live = pd.read_csv(LIVE_CSV, dtype=str)
svc = live["interruption"].fillna("").str.strip()
# The scraper searches NYCHA's History tab for Heat and Hot Water only, so every row is one or the other.
# Rows saved Oct-Dec 2026 before the scraper fix list every service run together ("HeatHot WaterWater...").
# A 60-day re-scrape on 2026-12-07 (separate Heat and Hot Water searches) relabelled 320 of them. The rest
# (Nov 25 - Dec 4) were not returned by either search, so they are other outage types (elevator, electric,
# water) that a faulty run let in. They are left out here; they remain in the scraper's master file.
JUMBLED = svc.str.startswith("HeatHot Water")
print(f"left out {int(JUMBLED.sum()):,} outage-site rows that are not heat or hot water outages")
live = live[svc.isin(["Heat", "Hot Water"])].copy()
live["when"] = pd.to_datetime(live["report_datetime"], errors="coerce")
live = live.dropna(subset=["when"]).drop_duplicates(["address", "interruption", "when"])
# Address looks like "DEV - Building 05 - 123 STREET ..." (sometimes double spaces instead of " - ")
m = live["address"].fillna("").str.extract(r"(Building\s+([\w-]+)|Entire Development|Sectional)\s*-?\s*(.*)$")
parts = pd.DataFrame({1: m[0], 2: m[2], "b": m[1]}, index=live.index)
site = pd.DataFrame({
    "src": "NYCHA outage site",
    "start": live["when"].dt.strftime("%Y-%m-%d %H:%M"),
    "end": pd.to_datetime(live["restoration_datetime"], errors="coerce").dt.strftime("%Y-%m-%d %H:%M"),
    "boro": live["borough"].fillna("").str.title(),
    "dev": live["development"].fillna("").str.strip().str.title(),
    "bldg": parts["b"].fillna(""),
    "addr": parts[2].fillna("").str.replace(r"\s+", " ", regex=True).str.strip(),
    "units": pd.to_numeric(live["units"], errors="coerce"),
    "service": svc.loc[live.index].map({"Heat": "Heat", "Hot Water": "Hot water"}),
    "scope": parts[1].fillna("").str.strip().map(lambda s: "Building" if s.startswith("Building")
                                                 else "Whole development" if s.startswith("Entire") else
                                                 "Part of development" if s.startswith("Sectional") else ""),
    "cause": live["planned"].fillna(""),
    "ref": "",
})

# ---- Link records that describe the same outage ----
# When both sources record the same outage, NYCHA's site shows exactly the work order's start time,
# so a site report matches FOIL work orders for the same development opened in the same minute.
foil["k"] = [key(d, t) + "|" + v for d, t, v in zip(foil_dev, foil_t, foil["service"])]
site["k"] = [key(d, t) + "|" + v for d, t, v in zip(live["development"], live["when"], site["service"])]
wo_by_key = foil.groupby("k")["ref"].agg(lambda r: sorted(r))
site_keys = set(site["k"])
site["link"] = site["k"].map(lambda k: ", ".join(wo_by_key[k]) if k in wo_by_key else "")
foil["link"] = foil["k"].map(lambda k: "On outage site" if k in site_keys else "")
# A site report that matches a FOIL work order is the same outage: kept, but not counted again
site["dup"] = site["link"] != ""
foil["dup"] = False
print(f"linked: {int(site['dup'].sum())} outage-site reports match FOIL work orders "
      f"({int((foil['link'] != '').sum())} work orders)")

rows = pd.concat([foil, site], ignore_index=True).drop(columns="k")
for c in ["dev", "addr"]:
    rows[c] = rows[c].map(lambda v: tidy(v) if isinstance(v, str) and v else v)
rows = rows.sort_values("start", ascending=False)
hours = (pd.to_datetime(rows["end"]) - pd.to_datetime(rows["start"])).dt.total_seconds() / 3600
rows["hours"] = hours.round(1)
rows = rows.astype(object).where(rows.notna(), None)
cols = ["src", "start", "end", "hours", "boro", "dev", "bldg", "addr", "units", "service", "scope", "cause", "ref", "link", "dup"]
meta = {"built": datetime.now().strftime("%Y-%m-%d %H:%M"), "site_last": site["start"].max(),
        "foil": int(len(foil)), "foil_hw": int(len(foil_hw)), "site": int(len(site)), "dups": int(site["dup"].sum()), "cols": cols}
# ---- Data dictionary: one definition per column, written to the page and to DATA_DICTIONARY.md ----
DICT = [
    # (csv name, label on page, type, description, FOIL source field, outage-site source field)
    ("source", "Source", "text", "Where the record comes from: \"FOIL work order\" (NYCHA work orders released under FOIL LS-2025-1421613) or \"NYCHA outage site\" (a report posted on my.nycha.info/Outages, collected by this project's scraper).", "—", "—"),
    ("started", "Started", "date-time", "When the outage began. FOIL: when the work order was opened. Outage site: NYCHA's reported start time. Local New York time, YYYY-MM-DD HH:MM.", "Created On", "report_datetime"),
    ("ended", "Ended", "date-time", "FOIL: when the work order was closed, which can be later than when heat came back (long tickets tend to close during office hours). Outage site: NYCHA's posted restoration time. Blank if not recorded.", "Restored On / Ticket Closed on", "restoration_datetime"),
    ("hours", "Hours", "number", "Ended minus Started, in hours, one decimal. For FOIL records this measures how long the ticket was open, not necessarily how long heat was out.", "derived", "derived"),
    ("borough", "Borough", "text", "Borough as given by each source. NYCHA's FOIL files place Staten Island buildings under Queens; the scraper's borough is sometimes wrong (for example Riis appears as Brooklyn).", "Borough", "borough"),
    ("development", "Development", "text", "NYCHA development name.", "Development", "development"),
    ("building", "Bldg #", "text", "FOIL: NYCHA development (TDS) number and building number, e.g. 018.05 = development 18, building 5. Outage site: the building number within the development, when the report names one building; blank for whole-development or sectional reports.", "Building #", "parsed from address"),
    ("address", "Address", "text", "FOIL: street address from NYC Open Data's NYCHA Residential Addresses, matched on building number (blank if the building is not on the city's list). Outage site: the address NYCHA posted.", "matched", "parsed from address"),
    ("apartments", "Apts", "number", "Apartments affected. FOIL: units in the building. Outage site: units NYCHA listed for the report, which for a whole development can be in the thousands.", "Units", "units"),
    ("service", "Service", "text", "\"Heat\" or \"Hot water\". FOIL: Problem Code NOHEAT is Heat, NOHOTWATER is Hot water. Outage site: the scraper searches NYCHA's History tab separately for Heat and for Hot Water and labels each report by the search that found it. One outage can appear twice on the outage site, once for heat and once for hot water.", "Problem Code", "interruption"),
    ("covers", "Covers", "text", "What the report applies to: Building, Part of development (sectional), or Whole development. FOIL work orders are always one building.", "Building", "parsed from address"),
    ("cause_or_type", "Cause / type", "text", "FOIL: NYCHA's probable cause (e.g. Distribution - Building Steam Stop). Outage site: Planned or Unplanned.", "Probable Cause", "planned"),
    ("work_order", "—", "text", "FOIL work order number. Blank for outage-site reports. (In the download only.)", "Work Order #", "—"),
    ("same_outage_as", "Same outage as", "text", "Links records that describe the same outage. On an outage-site report: the FOIL work order number(s) for the same development and service opened in the same minute. On a FOIL work order: \"On outage site\" if a matching report exists.", "derived", "derived"),
    ("duplicate", "—", "true/false", "True for outage-site reports already counted as FOIL work orders. They are hidden from the table so each outage is counted once, and included in the download so the matches can be checked.", "derived", "derived"),
]
md = ["# Data dictionary: NYCHA heat outage records", "",
      "One row per outage record in `database/records.js` and in the page's CSV download. Built by `make_database.py`.", "",
      "| Column | Label on page | Type | Description | FOIL field | Outage-site field |", "|---|---|---|---|---|---|"]
md += [f"| `{c}` | {l} | {t} | {d.replace('|', '/')} | {f} | {w} |" for c, l, t, d, f, w in DICT]
md += ["", "## Sources", "",
       "- **FOIL LS-2025-1421613**: NYCHA work orders for building-wide no-heat (NOHEAT) and no-hot-water (NOHOTWATER) outages, Oct 2020 – Nov 2025. Cleaned in `analysis.ipynb` (duplicates across NYCHA's files removed).",
       "- **NYCHA outage site**: https://my.nycha.info/Outages/Outages.aspx (History tab), collected by Amanda Fernandez's scraper (`~/nycha-outages`), which began on Feb 15, 2026. That day `scrape_comprehensive_history.py` requested every season back to 2020; the site returned reports only from Oct 1, 2024. Since then `auto_update.py` has added new reports at 8 am and 10 pm. Repeated reports of the same address and start time are kept once.",
       "", "## Counting each outage once", "",
       "The sources overlap from October 2024 to November 2025. Matching outages have identical start times, so a site report is linked to FOIL work orders for the same development opened in the same minute. "
       f"{int(site['dup'].sum())} site reports are linked this way. Most site reports have no FOIL match because the FOIL records never include planned outages or whole-development outages."]
(OUT / "DATA_DICTIONARY.md").parent.mkdir(exist_ok=True)
(OUT / "DATA_DICTIONARY.md").write_text("\n".join(md) + "\n")

OUT.mkdir(exist_ok=True)
(OUT / "records.js").write_text("window.COLS=" + json.dumps(cols) + ";\nwindow.ROWS="
                                + json.dumps(rows[cols].values.tolist(), separators=(",", ":"), default=str)
                                + ";\nwindow.META=" + json.dumps(meta)
                                + ";\nwindow.DICT=" + json.dumps(DICT) + ";\n")
print(f"{len(rows):,} records ({len(foil):,} FOIL work orders incl. {len(foil_hw)} hot water, {len(site):,} outage-site reports); "
      f"database/records.js {(OUT / 'records.js').stat().st_size / 1e6:.1f} MB")
