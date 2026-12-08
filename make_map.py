"""Map NYCHA no-heat outages by building (FOIL LS-2025-1421613).

Run from this folder:  python3 make_map.py
Needs output/no_heat_outages_clean.csv (made by analysis.ipynb) and the NYC Open Data
reference file data/reference/nycha_residential_addresses.csv (dataset 3ub5-4ph8).

Writes:
  output/outage_map.html          interactive map (open in a browser)
  output/buildings_mapped.csv     one row per building with location and outage counts
  output/buildings_not_mapped.csv buildings whose development is not in the city's address list
"""
import json
from pathlib import Path

import pandas as pd

OUT = Path("output")
outages = pd.read_csv(OUT / "no_heat_outages_clean.csv", dtype={"Building #": str},
                      parse_dates=["created", "closed"])
ref = pd.read_csv("data/reference/nycha_residential_addresses.csv", dtype=str)

# --- Join key: FOIL "Building #" 018.05 = development (TDS) 18, building 5 ---------------
outages["tds"] = outages["Building #"].str.split(".").str[0].astype(int)
outages["bldg"] = outages["Building #"].str.split(".").str[1].astype(int)
ref["tds"] = pd.to_numeric(ref["TDS #"], errors="coerce")
ref["bldg"] = pd.to_numeric(ref["BUILDING #"], errors="coerce")
ref["lat"] = pd.to_numeric(ref["LATITUDE"], errors="coerce")
ref["lon"] = pd.to_numeric(ref["LONGITUDE"], errors="coerce")
ref = ref.dropna(subset=["tds", "bldg", "lat", "lon"])

# The address list has one row per stairhall/entrance; collapse to one point per building
locations = (ref.groupby(["tds", "bldg"])
                .agg(lat=("lat", "mean"), lon=("lon", "mean"),
                     address=("ADDRESS", lambda a: " / ".join(sorted(set(a))[:3])),
                     zip_code=("ZIP CODE", "first"),
                     neighborhood=("NEIGHBORHOOD TABULATION AREA NAME", "first"),
                     council_district=("CITY COUNCIL DISTRICT", "first"))
                .reset_index())

# --- One row per building with its outage history --------------------------------------
def history(g):
    g = g.sort_values("created")
    return pd.Series({
        "development": g["Development"].iloc[0].title(),
        "borough": g["borough_name"].iloc[0],
        "building": g["Building #"].iloc[0],
        "units": int(g["units"].max()),
        "outages": len(g),
        "seasons": g["season"].nunique(),
        "first_outage": g["created"].min().strftime("%Y-%m-%d"),
        "last_outage": g["created"].max().strftime("%Y-%m-%d"),
        "dates": [d.strftime("%b %-d, %Y") for d in g["created"]],
        "by_season": g["season"].value_counts().sort_index().to_dict(),
    })

buildings = outages.groupby(["tds", "bldg"]).apply(history, include_groups=False).reset_index()
buildings = buildings.merge(locations, on=["tds", "bldg"], how="left")
mapped = buildings.dropna(subset=["lat"]).sort_values("outages", ascending=False)
not_mapped = buildings[buildings["lat"].isna()].sort_values("outages", ascending=False)

mapped.drop(columns=["dates", "by_season"]).to_csv(OUT / "buildings_mapped.csv", index=False)
not_mapped[["development", "borough", "building", "units", "outages", "seasons", "first_outage",
            "last_outage"]].to_csv(OUT / "buildings_not_mapped.csv", index=False)

share = outages.set_index(["tds", "bldg"]).index.isin(mapped.set_index(["tds", "bldg"]).index).mean()
print(f"{len(mapped):,} buildings mapped ({share:.0%} of outages); {len(not_mapped):,} buildings not in the city's list")

# --- Build the HTML map (Leaflet) --------------------------------------------------------
points = mapped[["development", "borough", "building", "address", "neighborhood", "council_district",
                 "units", "outages", "seasons", "first_outage", "last_outage", "dates", "by_season",
                 "lat", "lon"]].round({"lat": 6, "lon": 6}).to_dict("records")
unmapped_rows = not_mapped[not_mapped["outages"] >= 3][
    ["development", "borough", "building", "outages", "seasons"]].to_dict("records")

stats = {
    "work_orders": int(len(outages)),
    "buildings": int(len(buildings)),
    "mapped": int(len(mapped)),
    "share": f"{share:.0%}",
    "repeat5": int((buildings["outages"] >= 5).sum()),
    "repeat10": int((buildings["outages"] >= 10).sum()),
    "start": outages["created"].min().strftime("%b %Y"),
    "end": outages["created"].max().strftime("%b %Y"),
}

html = (Path(__file__).with_name("map_template.html").read_text()
        .replace("__POINTS__", json.dumps(points))
        .replace("__UNMAPPED__", json.dumps(unmapped_rows))
        .replace("__STATS__", json.dumps(stats)))
(OUT / "outage_map.html").write_text(html)
print("Map written to", (OUT / "outage_map.html").resolve())
