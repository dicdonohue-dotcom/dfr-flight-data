# DFR flight data

Public data on police Drone as First Responder (DFR) programs, gathered to test the DFR ROI calculator against real agencies.

## What's here

| Path | What it is |
|---|---|
| `data/dashboards/cdw_index_ann.csv` | 109 agencies with 500+ public flight records: platform, flights, date range, annualized flights. Source: [CityDroneWatch](https://citydronewatch.com/agencies/) (234 agencies in all). |
| `data/dashboards/monthly.csv` | Month-by-month flights (Dec 2025 – Nov 2026) for 22 agencies, with median flight time and purpose mix. |
| `data/dashboards/aerodome.csv` | Call outcomes from 23 Flock Aerodome community dashboards: calls responded, response time, cleared with no patrol, first on scene. |
| `data/dashboards/dfr_dashboard_data.xlsx` | All of the above plus a summary and a mapping to calculator inputs. |
| `data/combined/agency_year.csv` / `.xlsx` | **One row per agency (254), Dec 2025 – Nov 2026**, mapped to calculator inputs. Built by `analysis/build_agency_year.py` and `analysis/build_workbook.py`. |
| `data/combined/summary.csv` | Median and quartiles of each calculator input across agencies. |
| `data/citydronewatch/` | All 234 CityDroneWatch agencies (every vendor): agency list with feed URL, month-by-month flights, purpose mix. |
| `data/skydio/` | 12 months of flights (takeoff, airborne minutes, stated purpose) for 156 agencies, straight from each agency's Skydio ArcGIS feed; `feeds.csv` lists all 930 Skydio feeds checked. |
| `data/brinc/` | All 37 BRINC LiveOps dashboards: per-flight log, call types, and the outcome tiles (first on scene, avoided dispatch, arrests). |
| `data/roi-test/` | First test: Chula Vista, Cincinnati, Oceanside and Orlando run through the calculator's subscription math, with a source for every input. |
| `analysis/roi_model.py` | Python port of the calculator's subscription-option math used for that test. Run from the repo root. |
| `scrapers/` | Scrapers (see below). They check robots.txt where the host publishes one, identify themselves, and pause between requests. |

## Refreshing the data

```
python scrapers/citydronewatch_monthly.py data/citydronewatch        # ~15 min
python scrapers/brinc_liveops.py data/brinc                          # ~15 min
python scrapers/skydio_discover.py data/skydio/feeds.csv data/citydronewatch/agencies.csv   # ~30 min
python scrapers/skydio_arcgis.py data/citydronewatch/agencies.csv data/skydio/cdw           # ~45 min
python scrapers/skydio_arcgis.py data/skydio/extra_feeds.csv data/skydio/extra
python analysis/build_agency_year.py && python analysis/build_workbook.py
```

How each source is read:
- **BRINC**: dashboard list from `dashboard.liveops.brincdrones.com/sitemap.xml`; the page's own JSON calls `api.liveops.brincdrones.com/dfr/missions/aggregate?slug=` and `/list?slug=&limit=100&offset=`. Six agencies hide the flight list (403); their summary tiles are still used. Signed GPS-track URLs are dropped.
- **Skydio**: each dashboard reads a public ArcGIS layer `services7.arcgis.com/mnhQTdIYDA7UoY2l/arcgis/rest/services/<org id>-production/FeatureServer/0`. Rows are flight segments, merged by `flight_id`. Only `flight_id, takeoff, landing, flight_purpose` are requested; the layer's pilot e-mail, description and serial fields are never pulled.
- **CityDroneWatch**: agency list from `llms.txt`, then each agency's `index.md` and `flights/index.json`.
- **Flock Aerodome**: not re-scraped. Dashboards now serve `robots.txt: Disallow: /` and a Cloudflare bot challenge, so `aerodome.csv` keeps the figures gathered earlier, and monthly flight counts for 56 Flock agencies come from CityDroneWatch.

## Headline numbers, Dec 2025 – Nov 2026 (145 established programs: 6+ active months, 100+ flights)

| Calculator input | Agencies | 25th pct | Median | 75th pct |
|---|---:|---:|---:|---:|
| Flights a year | 145 | 575 | 1,116 | 2,275 |
| Median airborne minutes per flight | 108 | 10.1 | 11.9 | 14.0 |
| Calls / incidents as % of flights with a stated purpose | 47 | 45% | 79% | 94% |
| Calls cleared with no patrol (BRINC 32, Flock 19) | 51 | 0.3% | 2.3% | 8.6% |
| Drone first on scene (BRINC 32, Flock 22) | 54 | 12% | 39% | 63% |
| Drone response time, seconds (Flock only) | 19 | 58 | 80 | 105 |

By platform: no-dispatch median is 1.9% on BRINC and 7.9% on Flock; first on scene is 17% on BRINC and 62.5% on Flock. BRINC tiles depend on officers tagging outcomes, so they likely undercount.

## Earlier headline numbers (2026-12-12, first pass)

- Median agency: ~1,500 flights a year (middle half 870 – 2,500). Largest: Las Vegas Metro ~26k, Cincinnati 22.7k.
- Flock dashboards (19 agencies with 25+ calls): calls cleared with no patrol median 7.9% (range 0 – 43%), drone response 91 s median, first on scene 60% median.

## Caveats

- Aerodome dashboards don't state their time window, and "calls responded" counts only CAD-linked calls, far fewer than flights.
- Purpose labels vary; many flights are "not stated" or "other".
- CityDroneWatch is a third party (Korvid Labs) republishing agency records; it says records may be incomplete.
- Skydio purpose text is free-form per agency; `analysis/build_agency_year.py` classifies it with keywords (response, patrol support, training, event, not stated).
- BRINC outcome tiles are all-time, not 12-month.
- The year-over-year growth sample is thin: 12 agencies have a full prior year (median +23%).
