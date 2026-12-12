# DFR flight data

Public data on police Drone as First Responder (DFR) programs, gathered to test the DFR ROI calculator against real agencies.

## What's here

| Path | What it is |
|---|---|
| `data/dashboards/cdw_index_ann.csv` | 109 agencies with 500+ public flight records: platform, flights, date range, annualized flights. Source: [CityDroneWatch](https://citydronewatch.com/agencies/) (234 agencies in all). |
| `data/dashboards/monthly.csv` | Month-by-month flights (Dec 2025 – Nov 2026) for 22 agencies, with median flight time and purpose mix. |
| `data/dashboards/aerodome.csv` | Call outcomes from 23 Flock Aerodome community dashboards: calls responded, response time, cleared with no patrol, first on scene. |
| `data/dashboards/dfr_dashboard_data.xlsx` | All of the above plus a summary and a mapping to calculator inputs. |
| `data/roi-test/` | First test: Chula Vista, Cincinnati, Oceanside and Orlando run through the calculator's subscription math, with a source for every input. |
| `analysis/roi_model.py` | Python port of the calculator's subscription-option math used for that test. Run from the repo root. |
| `scrapers/` | Scripts for refreshing the data once the vendor hosts are reachable. They check robots.txt and pause between requests. |

## Headline numbers (as of 2026-12-12)

- Median agency: ~1,500 flights a year (middle half 870 – 2,500). Largest: Las Vegas Metro ~26k, Cincinnati 22.7k.
- Flock dashboards (19 agencies with 25+ calls): calls cleared with no patrol median 7.9% (range 0 – 43%), drone response 91 s median, first on scene 60% median.

## Caveats

- Aerodome dashboards don't state their time window, and "calls responded" counts only CAD-linked calls, far fewer than flights.
- Purpose labels vary; many flights are "not stated" or "other".
- CityDroneWatch is a third party (Korvid Labs) republishing agency records; it says records may be incomplete.
- Raw Skydio and BRINC dashboard data (e.g. `dashboard.liveops.brincdrones.com/FrederickMD`) is not pulled yet. Those dashboards need a browser or direct API access.
