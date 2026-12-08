# NYCHA heat outages: analysis notes
*From my working session with Claude, Dec 7, 2026*

## The data
- **Source:** NYCHA FOIL request **LS-2025-1421613** (logs of planned and unplanned heat and hot-water outages in NYCHA developments). Filed Dec 2, 2025, closed Sep 9, 2026.
- NYCHA delivered **7 PDFs** through a OneDrive link ("Production 09_09_2026"). I downloaded them on Dec 7, 2026.
  - `Set1_2020Oct_2021May.pdf` … `Set5_2024Oct_2025May.pdf`: one per heat season
  - `Set6_2026Oct_2025Nov.pdf`: NYCHA's file name; its records actually run **Oct 2024 to Nov 2025**
  - `Vendor and Material Information.pdf`: 9 rows of vendor and material purchases tied to work orders
- **Also saved to Google Drive** (amandazm2000zm@gmail.com) in the folder "NYCHA FOIL LS-2025-1421613".
- NYCHA asked for an email confirming I received the records. **I haven't sent it yet.**

## Files in this folder
| File | What it is |
|---|---|
| `pdfs/` | Original PDFs from NYCHA |
| `extract_foil.py` | Script that pulled the tables out of the PDFs |
| `data/` | One CSV per PDF, plus `ALL_SEASONS_heat_outages.csv` (all seasons combined) |
| `NYCHA_FOIL_1421613_heat_outages.xlsx` | Everything in one Excel workbook, with a README sheet |
| `analysis.ipynb` | **The analysis code.** Run with Kernel → Restart & Run All |
| `output/` | Charts (PNG) and summary tables (CSV) the notebook saves |
| `make_map.py` + `map_template.html` | Build the interactive map → `output/outage_map.html` |
| `build_notebook.py` | Regenerates `analysis.ipynb` from scratch (only needed if the notebook gets messed up) |
| `data/reference/` | NYC Open Data files used for mapping: NYCHA Residential Addresses (3ub5-4ph8), NYCHA development boundaries (phvi-damg) |

## How the PDFs were converted
- The PDFs hold real text (not scans), so nothing was retyped. Columns were set from the header positions on each page.
- **Row counts match the PDFs exactly** (3,519 work-order rows plus 9 vendor rows).
- Every date, building number, unit count and ZZSRNUM ticket number passed a format check.
- Wrapped cell text belongs to the row **below** it in these PDFs (cells are bottom-aligned), which the script handles.
- "QS" is NYCHA's code for Queens. Some cause wording changed over time (for example "Steam Supply Line Distribution" in 2024–25). That is NYCHA's own wording, not an extraction error.

## Cleaning decisions
0. **Extraction fixes:** in 6 rows (all from 2021-22), a long development name was cut off and glued to the Failure Code ("…FRANKLIN AVENHEATOUTAGE"). These are now split correctly.
1. **Duplicates:** Set 6 repeats all 566 work orders from the 2024–25 file. Keeping each work order once leaves **2,953 unique outages** (2,886 no-heat, 67 no-hot-water).
2. **Seasons:** each outage is labeled with the heat season it falls in (Oct–May). **2025-26 only covers Oct–Nov 2025**, so don't compare it to full seasons.
3. **Work orders vs. incidents:** NYCHA opens one work order per building. Work orders opened in the same development in the same minute are grouped into one **incident**. **2,886 no-heat work orders = 1,163 incidents.** 385 incidents hit more than one building, and the largest hit 19.
4. **Development names:** NYCHA spells some names differently across files ("RANDALL AVENUE- BALCOM AVENUE" vs "RANDALL AVENUE-BALCOM AVENUE"). Each development now uses its most common name, matched on the development number (the part of "Building #" before the dot).
5. **Apartment counts:** adding up "# of Units" counts a building again every time it loses heat. That measures apartment-outages, **not unique households** (NYCHA's own 2020-21 FOIL note warns about this too).

## Main findings so far
**Outages per season (no heat):**

| Season | Work orders | Incidents | Buildings | Apartment-outages |
|---|---|---|---|---|
| 2020-21 | 458 | 224 | 306 | 39,576 |
| 2021-22 | 539 | 249 | 353 | 54,062 |
| 2022-23 | 541 | 237 | 354 | 43,963 |
| 2023-24 | 650 | 223 | 435 | 56,179 |
| 2024-25 | 562 | 191 | 336 | 51,327 |
| 2025-26 (Oct–Nov only) | 136 | 39 | 107 | 12,202 |

- **When:** outages are spread through the season at roughly 450–500 a month from Nov to Mar (full seasons combined).
- **Where:** Brooklyn has the most work orders (1,074), then Manhattan (916), the Bronx (765) and Queens (131).
- **Top developments:** Pelham Parkway, Bronx (223 work orders, 23 buildings); Riis, Manhattan (119); Lincoln, Manhattan (109); Red Hook West (90); WSUR Brownstones (88). Check `outages_per_building` before ranking, since big developments naturally have more.
- **Repeat buildings:** **169 buildings lost heat 5+ times, and 36 lost it 10+ times.** Riis 018.05 and 018.04 lost heat 17 times each, across 6 seasons (Feb 2021 to Oct 2025).
- **Causes:** the most common are building steam stops and valves (973), then steam supply lines (382 under the 2024–25 wording, plus older wordings) and risers (407).

## Map of repeat buildings (`output/outage_map.html`)
- Each building is matched to NYC Open Data's **NYCHA Residential Addresses** on development number + building number (`018.05` = development 18, building 5).
- **945 of 1,085 buildings (90% of outages) mapped to an exact location.** Each circle is one building, sized and colored by number of outages. Click one for its address, apartments, outages by season and every outage date.
- **140 buildings couldn't be mapped:** their developments (Williamsburg, Bay View, Samuel, Eastchester Gardens, Edenwald and others) aren't on either city list, most likely because they moved to private management (PACT/RAD). They're in `output/buildings_not_mapped.csv` and listed on the map page. To map them, I'd need addresses from another source, such as an older version of the NYCHA address list.
- The map draws on a basemap from the internet (Esri), so it needs a connection to display.

## Story map (`story_map/`)
- Pudding-style scrollytelling page: "The buildings that keep going cold." Story cards scroll over a sticky map that flies citywide → repeat buildings → Riis → Red Hook West → Pelham Parkway → explore mode.
- **Real 3D buildings:** footprints and roof heights from NYC Open Data Building Footprints (5zhs-2jue), matched by BIN. All 1,800 NYCHA buildings on the city list are drawn, with buildings that had no outages in gray for context.
- Explore mode: search a development, filter by outage count, 2D/3D toggle, click any building for its history.
- **Mapbox:** paste your token into `story_map/config.js`. Without it, the page uses MapLibre (open source, no token). See `story_map/README.md`.
- ✏️ The story text is a factual draft built only from the numbers above. Edit it in `story_map/index.html`.

## ⚠️ Big caveat: outage durations
The end-time column is **"Restored On / Ticket Closed on."** The evidence suggests it's often when someone closed the ticket, not when heat came back:
- Durations form **two separate clusters**, a few hours or about 3–10 days, with almost nothing around 2 days.
- The typical (median) time swings between seasons, from about 10 hours (2020-21, 2022-23, 2024-25) to about 70–78 hours (2021-22, 2023-24).
- Tickets open **36h+** were closed **0% overnight and 1% on weekends**, almost only during weekday office hours. Short tickets close around the clock (10% overnight, 17% weekends), which is what real repairs look like.
- At first, tickets closed at the same minute looked like batch paperwork. They turned out to be mostly **one incident across several buildings**, so that isn't the explanation.

**Until NYCHA explains it, say "time until NYCHA closed the ticket," not "how long residents were without heat."**

## Questions to send NYCHA
1. Is "Restored On / Ticket Closed on" the time heat was restored? Is there a separate restoration timestamp?
2. Why are tickets in 2021-22 and 2023-24 typically open so much longer?
3. Set 6 is named "2026Oct_2025Nov" but covers Oct 2024 to Nov 2025. Is that the intended range?
4. Why do 971 work orders have a blank Resolution Code?

## Possible story angles
- **Repeat buildings:** the same buildings losing heat season after season (Riis, Red Hook, Farragut, Sumner).
- **Pelham Parkway:** by far the most outages of any development.
- **Duration and accountability:** how long tickets stay open, and what that does or doesn't tell us about restoration.

## Next steps
- [ ] Confirm receipt of the records with NYCHA (foil@nycha.nyc.gov)
- [ ] Send NYCHA the questions above
- [ ] Pick a story angle and go deeper in `analysis.ipynb`

## Boroughs (by where the building stands)
NYCHA's own borough field files Staten Island buildings under Queens, so the story map counts each work order in the borough where the building actually stands (city address list). Work orders, with the share of NYCHA buildings that lost heat at least once:
- Brooklyn 1,074 (56%)
- Manhattan 916 (63%)
- Bronx 765 (65%)
- Queens 124 (25%)
- Staten Island 7 (11%)

No building in Queens or Staten Island lost heat 5+ times.

## Upper West Side
Covers the city's three Upper West Side neighborhood areas (Central, Manhattan Valley, Lincoln Square). Files: `output/upper_west_side_buildings.csv` and `output/upper_west_side_outages.csv`.
- 80 NYCHA buildings in 15 developments. 48 lost heat at least once, across 113 work orders.
- WSUR Brownstones (36 buildings on West 91st–94th): 88 work orders, but only **13 separate breakdowns**. One steam stop in Jan 2023 hit 19 buildings at once. Raw work-order counts overstate repeat failure here.
- 32 West 91st St (178.16) lost heat 6 times, the most in the neighborhood.
- Amsterdam Houses (13 buildings) had none. Douglass I and II had 8 between them.
- 2022-23 was the worst season (50 work orders). Most common causes: steam stops/valves (46) and risers (33).
