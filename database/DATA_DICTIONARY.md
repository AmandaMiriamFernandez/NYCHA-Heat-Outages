# Data dictionary: NYCHA heat outage records

One row per outage record in `database/records.js` and in the page's CSV download. Built by `make_database.py`.

| Column | Label on page | Type | Description | FOIL field | Outage-site field |
|---|---|---|---|---|---|
| `source` | Source | text | Where the record comes from: "FOIL work order" (NYCHA work orders released under FOIL LS-2025-1421613) or "NYCHA outage site" (a report posted on my.nycha.info/Outages, collected by this project's scraper). | — | — |
| `started` | Started | date-time | When the outage began. FOIL: when the work order was opened. Outage site: NYCHA's reported start time. Local New York time, YYYY-MM-DD HH:MM. | Created On | report_datetime |
| `ended` | Ended | date-time | FOIL: when the work order was closed, which can be later than when heat came back (long tickets tend to close during office hours). Outage site: NYCHA's posted restoration time. Blank if not recorded. | Restored On / Ticket Closed on | restoration_datetime |
| `hours` | Hours | number | Ended minus Started, in hours, one decimal. For FOIL records this measures how long the ticket was open, not necessarily how long heat was out. | derived | derived |
| `borough` | Borough | text | Borough as given by each source. NYCHA's FOIL files place Staten Island buildings under Queens; the scraper's borough is sometimes wrong (for example Riis appears as Brooklyn). | Borough | borough |
| `development` | Development | text | NYCHA development name. | Development | development |
| `building` | Bldg # | text | FOIL: NYCHA development (TDS) number and building number, e.g. 018.05 = development 18, building 5. Outage site: the building number within the development, when the report names one building; blank for whole-development or sectional reports. | Building # | parsed from address |
| `address` | Address | text | FOIL: street address from NYC Open Data's NYCHA Residential Addresses, matched on building number (blank if the building is not on the city's list). Outage site: the address NYCHA posted. | matched | parsed from address |
| `apartments` | Apts | number | Apartments affected. FOIL: units in the building. Outage site: units NYCHA listed for the report, which for a whole development can be in the thousands. | Units | units |
| `service` | Service | text | "Heat" or "Hot water". FOIL: Problem Code NOHEAT is Heat, NOHOTWATER is Hot water. Outage site: the scraper searches NYCHA's History tab separately for Heat and for Hot Water and labels each report by the search that found it. One outage can appear twice on the outage site, once for heat and once for hot water. | Problem Code | interruption |
| `covers` | Covers | text | What the report applies to: Building, Part of development (sectional), or Whole development. FOIL work orders are always one building. | Building | parsed from address |
| `cause_or_type` | Cause / type | text | FOIL: NYCHA's probable cause (e.g. Distribution - Building Steam Stop). Outage site: Planned or Unplanned. | Probable Cause | planned |
| `work_order` | — | text | FOIL work order number. Blank for outage-site reports. (In the download only.) | Work Order # | — |
| `same_outage_as` | Same outage as | text | Links records that describe the same outage. On an outage-site report: the FOIL work order number(s) for the same development and service opened in the same minute. On a FOIL work order: "On outage site" if a matching report exists. | derived | derived |
| `duplicate` | — | true/false | True for outage-site reports already counted as FOIL work orders. They are hidden from the table so each outage is counted once, and included in the download so the matches can be checked. | derived | derived |

## Sources

- **FOIL LS-2025-1421613**: NYCHA work orders for building-wide no-heat (NOHEAT) and no-hot-water (NOHOTWATER) outages, Oct 2020 – Nov 2025. Cleaned in `analysis.ipynb` (duplicates across NYCHA's files removed).
- **NYCHA outage site**: https://my.nycha.info/Outages/Outages.aspx (History tab), collected by Amanda Fernandez's scraper (`~/nycha-outages`), which began on Feb 15, 2026. That day `scrape_comprehensive_history.py` requested every season back to 2020; the site returned reports only from Oct 1, 2024. Since then `auto_update.py` has added new reports at 8 am and 10 pm. Repeated reports of the same address and start time are kept once.

## Counting each outage once

The sources overlap from October 2024 to November 2025. Matching outages have identical start times, so a site report is linked to FOIL work orders for the same development opened in the same minute. 176 site reports are linked this way. Most site reports have no FOIL match because the FOIL records never include planned outages or whole-development outages.
