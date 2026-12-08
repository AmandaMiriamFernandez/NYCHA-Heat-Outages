"""Download NYC building footprints (outline + roof height) for every NYCHA building.

Source: NYC Open Data "Building Footprints" (5zhs-2jue), matched on BIN from
"NYCHA Residential Addresses" (3ub5-4ph8). Run once:  python3 fetch_footprints.py
Writes data/reference/nycha_footprints.geojson
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

REF = Path("data/reference")
ref = pd.read_csv(REF / "nycha_residential_addresses.csv", dtype=str)
bins = sorted({b for b in ref["BIN"].dropna() if b.isdigit() and not b.endswith("000000")})
print(f"{len(bins):,} NYCHA BINs to fetch")

features = []
for i in range(0, len(bins), 150):
    chunk = bins[i:i + 150]
    where = "bin in(" + ",".join(f"'{b}'" for b in chunk) + ")"
    url = ("https://data.cityofnewyork.us/resource/5zhs-2jue.json?"
           + urllib.parse.urlencode({"$where": where, "$select": "bin,height_roof,the_geom", "$limit": 5000}))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                rows = json.load(r)
            break
        except Exception as e:  # the city API is sometimes briefly unavailable
            print("  retrying:", e); time.sleep(3 * (attempt + 1))
    else:
        raise SystemExit("Footprint API kept failing; try again later.")
    for row in rows:
        if row.get("the_geom"):
            features.append({"type": "Feature", "geometry": row["the_geom"],
                             "properties": {"bin": row["bin"],
                                            "height_ft": float(row.get("height_roof") or 0)}})
    print(f"  {min(i + 150, len(bins)):,}/{len(bins):,} BINs, {len(features):,} footprints")

(REF / "nycha_footprints.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}))
found = {f["properties"]["bin"] for f in features}
print(f"Saved {len(features):,} footprints; {len(found):,} of {len(bins):,} BINs found")
