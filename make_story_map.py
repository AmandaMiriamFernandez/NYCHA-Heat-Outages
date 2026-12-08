"""Build the data file for the scrollytelling 3D map in story_map/.

Run from this folder (after analysis.ipynb and fetch_footprints.py):  python3 make_story_map.py
Writes story_map/data.js  (building footprints + outage history, loaded by story_map/index.html)
"""
import json
from pathlib import Path

import pandas as pd

OUT = Path("output")
SITE = Path("story_map")
REF = Path("data/reference")

outages = pd.read_csv(OUT / "no_heat_outages_clean.csv", dtype={"Building #": str}, parse_dates=["created"])
ref = pd.read_csv(REF / "nycha_residential_addresses.csv", dtype=str)
footprints = json.loads((REF / "nycha_footprints.geojson").read_text())

# --- Every NYCHA building on the city list: development number + building number -> BINs, address
ref["tds"] = pd.to_numeric(ref["TDS #"], errors="coerce")
ref["bldg"] = pd.to_numeric(ref["BUILDING #"], errors="coerce")
ref = ref.dropna(subset=["tds", "bldg"])
ref[["tds", "bldg"]] = ref[["tds", "bldg"]].astype(int)
ref["lat"] = pd.to_numeric(ref["LATITUDE"], errors="coerce")
ref["lon"] = pd.to_numeric(ref["LONGITUDE"], errors="coerce")
buildings = (ref.groupby(["tds", "bldg"])
                .agg(development=("DEVELOPMENT", "first"), borough=("BOROUGH", "first"),
                     address=("ADDRESS", lambda a: " / ".join(sorted(set(a))[:2])),
                     neighborhood=("NEIGHBORHOOD TABULATION AREA NAME", "first"),
                     bins=("BIN", lambda b: sorted(set(b.dropna()))),
                     lat=("lat", "mean"), lon=("lon", "mean"))
                .reset_index())

# --- Outage history per building
outages["tds"] = outages["Building #"].str.split(".").str[0].astype(int)
outages["bldg"] = outages["Building #"].str.split(".").str[1].astype(int)
SEASONS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
hist = (outages.sort_values("created").groupby(["tds", "bldg"])
               .agg(outages=("Work Order #", "size"), units=("units", "max"),
                    dates=("created", lambda d: [x.strftime("%b %-d, %Y") for x in d]),
                    seasons=("season", lambda s: [int((s == x).sum()) for x in SEASONS]))
               .reset_index())
b = buildings.merge(hist, on=["tds", "bldg"], how="left")
b["outages"] = b["outages"].fillna(0).astype(int)

# --- Attach building info to each footprint (a building can have several BINs / footprints)
by_bin = {}
for row in b.itertuples():
    for bn in row.bins:
        by_bin[bn] = row

def r6(coords):
    return [r6(c) for c in coords] if isinstance(coords[0], list) else [round(coords[0], 6), round(coords[1], 6)]

feats, seen = [], set()
for f in footprints["features"]:
    row = by_bin.get(f["properties"]["bin"])
    if row is None:
        continue
    key = f"{row.tds}-{row.bldg}"
    props = {
        "id": key, "dev": row.development.title(), "bldg": f"{row.tds:03d}.{row.bldg:02d}",
        "boro": row.borough.title(), "addr": row.address.title(), "hood": row.neighborhood or "",
        "n": int(row.outages), "h": round(max(f["properties"]["height_ft"], 20) * 0.3048, 1),
    }
    if row.outages and key not in seen:  # store the long history once per building
        props.update({"units": int(row.units), "dates": row.dates, "seasons": row.seasons})
        seen.add(key)
    feats.append({"type": "Feature", "geometry": {"type": f["geometry"]["type"],
                  "coordinates": r6(f["geometry"]["coordinates"])}, "properties": props})

# Points (one per building) for the zoomed-out view
points = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.lon, 6), round(r.lat, 6)]},
           "properties": {"id": f"{r.tds}-{r.bldg}", "dev": r.development.title(), "bldg": f"{r.tds:03d}.{r.bldg:02d}",
                          "n": int(r.outages), "hood": r.neighborhood or ""}}
          for r in b.dropna(subset=["lat", "lon"]).itertuples()]

# Development centers, for the search box
devs = (b.groupby("development").agg(lat=("lat", "mean"), lon=("lon", "mean"), n=("outages", "sum"))
         .reset_index())
dev_list = [{"name": d.development.title(), "center": [round(d.lon, 5), round(d.lat, 5)], "n": int(d.n)}
            for d in devs.dropna().itertuples()]

mapped_share = outages.set_index(["tds", "bldg"]).index.isin(b[b["outages"] > 0].set_index(["tds", "bldg"]).index).mean()
stats = {"work_orders": int(len(outages)), "buildings_hit": int(outages.groupby(["tds", "bldg"]).ngroups),
         "repeat5": int((hist["outages"] >= 5).sum()), "repeat10": int((hist["outages"] >= 10).sum()),
         "nycha_buildings": int(len(b)), "mapped_share": f"{mapped_share:.0%}", "seasons": SEASONS}

# --- Borough by borough: work orders (all, mapped or not) and buildings on the city list
# NYCHA's own borough field files Staten Island buildings under Queens, so use where the building
# actually stands (city list); fall back to NYCHA's field for buildings not on the city list.
loc = buildings.drop_duplicates("tds").set_index("tds")["borough"].str.title()
outages["boro_loc"] = outages["tds"].map(loc).fillna(outages["borough_name"].str.title())
boros = []
for name, g in b.groupby(b["borough"].str.title()):
    wo = outages[outages["boro_loc"] == name]
    boros.append({"name": name, "work_orders": int(len(wo)), "apt_outages": int(wo["units"].sum()),
                  "developments": int(wo["Development"].nunique()), "buildings": int(len(g)),
                  "hit": int((g["outages"] > 0).sum()), "repeat5": int((g["outages"] >= 5).sum()),
                  "center": [round(g["lon"].mean(), 4), round(g["lat"].mean(), 4)],
                  "top": [{"dev": d.title(), "n": int(n)} for d, n in
                          wo.groupby("Development").size().sort_values(ascending=False).head(3).items()]})
boros.sort(key=lambda x: -x["work_orders"])
stats["boroughs"] = boros

SITE.mkdir(exist_ok=True)
(SITE / "data.js").write_text(
    "window.FOOTPRINTS=" + json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")) + ";\n"
    + "window.POINTS=" + json.dumps({"type": "FeatureCollection", "features": points}, separators=(",", ":")) + ";\n"
    + "window.DEVELOPMENTS=" + json.dumps(dev_list, separators=(",", ":")) + ";\n"
    + "window.STATS=" + json.dumps(stats) + ";\n")
print(f"{len(feats):,} footprints for {len(b):,} NYCHA buildings ({(b['outages']>0).sum():,} with outages); "
      f"{mapped_share:.0%} of outages mapped")
print(f"story_map/data.js: {(SITE / 'data.js').stat().st_size/1e6:.1f} MB")
