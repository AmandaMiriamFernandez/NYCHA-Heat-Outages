# Story map: "The buildings that keep going cold"

A scrollytelling 3D map of NYCHA no-heat outages (FOIL LS-2025-1421613).

## View it
The page loads its data from files, so open it through a small local server rather than double-clicking:

```
cd story_map
python3 -m http.server 8767
```
Then open http://localhost:8767 in your browser.

## Use Mapbox
Open `config.js` and paste your Mapbox **public** token (starts with `pk.`) between the quotes.
Without a token, the page uses MapLibre + OpenFreeMap, which look and work the same and need no account.
You can change the Mapbox basemap with `MAPBOX_STYLE` in the same file (for example `mapbox://styles/mapbox/dark-v11`).

## Edit the story
All story text is in `index.html`, inside `<div class="steps">`. Each `<section class="step">` is one card. Its `data-` settings control the camera:
- `data-center="lon,lat"`, `data-zoom`, `data-pitch` (tilt, 0–60), `data-bearing` (rotation)
- `data-min`: buildings with fewer outages than this turn gray
- `data-highlight="18-4,18-5"`: buildings drawn in orange (development number-building number)

To find a camera position: in explore mode, move the map where you want it, then run
`map.getCenter(), map.getZoom(), map.getPitch(), map.getBearing()` in the browser console.

## Rebuild the data
From the main project folder:
1. `analysis.ipynb` (Restart & Run All) → `output/no_heat_outages_clean.csv`
2. `python3 fetch_footprints.py` (only once; downloads building outlines)
3. `python3 make_story_map.py` → `story_map/data.js`

## Files
- `index.html`: page and story text
- `style.css`: design
- `app.js`: map layers, scroll steps, hover, click card, search and filters
- `config.js`: Mapbox token and style
- `data.js`: building footprints with outage history (generated)
