# NYCHA heat and hot water outages

By Amanda Fernandez

A searchable database of building-wide heat and hot water outages in New York City Housing Authority buildings.

**Live database:** https://amandamiriamfernandez.github.io/NYCHA-Heat-Outages/database/

## Sources

1. **NYCHA work orders, FOIL LS-2025-1421613.** Work orders for building-wide no-heat (NOHEAT) and no-hot-water (NOHOTWATER) outages, October 2020 to November 2025. The original PDFs are in `pdfs/`; the extracted tables are in `data/`.
2. **NYCHA's public outage site,** https://my.nycha.info/Outages/Outages.aspx. Collected by a separate scraper starting February 15, 2026. The site's history went back to October 1, 2024. New reports are added at 8 a.m. and 10 p.m.

Where both sources describe the same outage (same development, same service, same start minute), it is counted once.

## What's here

| Path | What it is |
|---|---|
| `database/` | The searchable database (`index.html`, `records.js`) and `DATA_DICTIONARY.md` |
| `make_database.py` | Builds `database/records.js` from both sources |
| `extract_foil.py` | Extracts the FOIL PDFs into CSVs |
| `build_notebook.py`, `analysis.ipynb` | Analysis of the FOIL work orders |
| `ANALYSIS_NOTES.md` | Findings and caveats |
| `story_map/` | Scrolling map of outages by building |
| `dashboard/` | Earlier building-level dashboard |
| `output/` | Charts, maps and summary tables |
| `data/reference/` | NYCHA building addresses, development boundaries and building footprints |

## What to keep in mind

- **Not every outage is here.** The work orders cover only building-wide outages NYCHA logged as no heat or no hot water. Single-apartment problems and 311 complaints are not included. The outage site shows an outage only after service is restored.
- **Records are not breakdowns.** NYCHA opens a work order for each building affected, so one breakdown can appear as several records.
- **Times are approximate.** A work order's closing time may be when the ticket was closed, not when service came back.

## Updating

`make_database.py` reads the scraper's master file at `~/nycha-outages/data/`. Run `python3 make_database.py`, then commit and push `database/records.js` to update the live site.
