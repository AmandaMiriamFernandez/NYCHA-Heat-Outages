"""Build the data for the searchable outage dashboard (dashboard/index.html).

Combines two sources, kept separate on the page:
  1. FOIL LS-2025-1421613: NYCHA work orders for building-wide no-heat outages, Oct 2020 - Nov 2025
  2. NYCHA's public outage site (my.nycha.info/Outages), collected daily by ~/nycha-outages (auto_update.py)

Run from this folder:  python3 make_dashboard.py      ->  dashboard/data.js
Re-run after the daily scraper update to refresh the live-site numbers.
"""
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

LIVE_CSV = Path.home() / "nycha-outages/data/nycha_master_dataset_20260215_162959.csv"
OUT = Path("dashboard")
norm = lambda s: re.sub(r"[^A-Z0-9]", "", str(s).upper())

# ---------- City list of NYCHA buildings ----------
ref = pd.read_csv("data/reference/nycha_residential_addresses.csv", dtype=str)
ref["tds"] = pd.to_numeric(ref["TDS #"], errors="coerce")
ref["bldg"] = pd.to_numeric(ref["BUILDING #"], errors="coerce")
ref = ref.dropna(subset=["tds", "bldg"]).astype({"tds": int, "bldg": int})
bl = (ref.groupby(["tds", "bldg"])
         .agg(dev=("DEVELOPMENT", "first"), boro=("BOROUGH", "first"),
              addr=("ADDRESS", lambda a: " / ".join(sorted(set(a))[:2])),
              hood=("NEIGHBORHOOD TABULATION AREA NAME", "first"))
         .reset_index())

# ---------- FOIL work orders ----------
SEASONS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
o = pd.read_csv("output/no_heat_outages_clean.csv", dtype={"Building #": str}, parse_dates=["created"])
o["tds"] = o["Building #"].str.split(".").str[0].astype(int)
o["bldg"] = o["Building #"].str.split(".").str[1].astype(int)
foil = (o.sort_values("created").groupby(["tds", "bldg"])
          .agg(foil=("Work Order #", "size"), foil_dev=("Development", "first"), foil_boro=("borough_name", "first"),
               foil_dates=("created", lambda d: [x.strftime("%Y-%m-%d") for x in d]),
               seasons=("season", lambda s: [int((s == x).sum()) for x in SEASONS]))
          .reset_index())
b = bl.merge(foil, on=["tds", "bldg"], how="outer")      # outer: keeps FOIL buildings missing from the city list
b["dev"] = b["dev"].fillna(b["foil_dev"])
b["boro"] = b["boro"].fillna(b["foil_boro"])
b["foil"] = b["foil"].fillna(0).astype(int)

# ---------- Live outage site (daily scrape) ----------
live = pd.read_csv(LIVE_CSV, dtype=str)
# Rows that clearly say "Heat" are confirmed heat outages. Since mid-October 2026 the scraper stores every
# service name run together ("HeatHot WaterWaterElevator..."), so those rows can't say which service failed:
# they are kept but flagged as unclear (u = True) and counted separately on the page. Hot-water-only rows are dropped.
svc = live["interruption"].fillna("").str.strip()
live = live[(svc == "Heat") | svc.str.startswith("HeatHot Water")].copy()
live["unclear"] = live["interruption"].str.strip() != "Heat"
live["when"] = pd.to_datetime(live["report_datetime"], errors="coerce")
live["back"] = pd.to_datetime(live["restoration_datetime"], errors="coerce")
live = live.dropna(subset=["when"]).drop_duplicates(["address", "when"])   # scraper sometimes stores a report twice
scope = live["address"].str.extract(r" - (Building [\w-]+|Entire Development|Sectional)")[0]
live["bnum"] = pd.to_numeric(scope.str.extract(r"Building 0*(\d+)$")[0], errors="coerce")
live["scope"] = scope.where(live["bnum"].isna(), "Building").fillna("Development")
live["dn"] = live["development"].map(norm)
live["planned"] = live["planned"].fillna("")
live["hours"] = ((live["back"] - live["when"]).dt.total_seconds() / 3600).round(1)

dev_tds = ref.assign(dn=ref["DEVELOPMENT"].map(norm)).groupby("dn")["tds"].agg(lambda t: sorted(set(t)))
b["dn"] = b["dev"].map(norm)

def rec(r):
    return {"d": r.when.strftime("%Y-%m-%d %H:%M"), "h": None if pd.isna(r.hours) else float(r.hours),
            "p": r.planned.lower().startswith("planned"), "s": r.scope, "u": bool(r.unclear)}

# Building-level reports attach to that building; whole-development and sectional reports attach to the development
blive = {}
for r in live[live["scope"] == "Building"].itertuples():
    blive.setdefault((r.dn, int(r.bnum)), []).append(rec(r))
dlive = {}
for r in live[live["scope"] != "Building"].itertuples():
    dlive.setdefault(r.dn, []).append(rec(r))

rows = []
for r in b.sort_values(["dev", "tds", "bldg"]).itertuples():
    own = sorted(blive.get((r.dn, r.bldg), []), key=lambda x: x["d"])
    rows.append({
        "id": f"{r.tds:03d}.{r.bldg:02d}", "dev": str(r.dev).title(), "boro": str(r.boro).title(),
        "addr": "" if pd.isna(r.addr) else r.addr.title(), "hood": "" if pd.isna(r.hood) else r.hood,
        "foil": r.foil, "foil_dates": r.foil_dates if isinstance(r.foil_dates, list) else [],
        "seasons": r.seasons if isinstance(r.seasons, list) else [0] * 6,
        "live": own, "on_list": not pd.isna(r.addr),
    })

devs = {}
for dn, recs in dlive.items():
    name = live.loc[live["dn"] == dn, "development"].iloc[0].strip().title()
    devs[name] = sorted(recs, key=lambda x: x["d"])
known = set(b["dn"])
unmatched = sorted({live.loc[live["dn"] == dn, "development"].iloc[0].strip().title()
                    for dn in set(live["dn"]) - known})

meta = {
    "built": datetime.now().strftime("%Y-%m-%d %H:%M"),
    "live_first": live["when"].min().strftime("%Y-%m-%d"), "live_last": live["when"].max().strftime("%Y-%m-%d %H:%M"),
    "live_rows": int((~live["unclear"]).sum()), "unclear_rows": int(live["unclear"].sum()),
    "unclear_since": live.loc[live["unclear"], "when"].min().strftime("%Y-%m-%d"), "foil_rows": int(len(o)), "seasons": SEASONS,
    "unmatched_live_devs": unmatched,
}
OUT.mkdir(exist_ok=True)
(OUT / "data.js").write_text("window.BUILDINGS=" + json.dumps(rows, separators=(",", ":")) + ";\n"
                             + "window.DEV_LIVE=" + json.dumps(devs, separators=(",", ":")) + ";\n"
                             + "window.META=" + json.dumps(meta) + ";\n")
print(f"{len(rows):,} buildings | FOIL work orders {len(o):,} | live-site heat outages {meta['live_rows']:,} "
      f"+ {meta['unclear_rows']:,} unclear "
      f"({meta['live_first']} to {meta['live_last']}) | {len(unmatched)} live developments not matched")
print(f"dashboard/data.js {(OUT / 'data.js').stat().st_size / 1e6:.1f} MB")
