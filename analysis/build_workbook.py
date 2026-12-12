"""Build data/combined/dfr_agency_year.xlsx from the combined CSVs. Run after build_agency_year.py."""
import csv
from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

NUMERIC = {"flights_12mo", "active_months", "flights_per_year", "median_airborne_min", "avg_airborne_min",
           "purpose_stated_pct", "response_pct_of_stated", "patrol_support_pct_of_stated", "training_pct_of_stated",
           "event_pct_of_stated", "est_calls_answered", "no_dispatch_pct", "first_on_scene_pct",
           "drone_response_sec", "calls_responded_dashboard", "agencies", "p25", "median", "p75", "min", "max",
           "flights"}
HEAD = PatternFill("solid", fgColor="0A1D43")


def conv(k, v):
    if k in NUMERIC and v not in ("", None):
        try:
            return float(v) if "." in str(v) else int(v)
        except ValueError:
            return v
    return v


def sheet(wb, title, rows, cols):
    ws = wb.create_sheet(title)
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = HEAD
    for r in rows:
        ws.append([conv(k, r.get(k, "")) for k in cols])
    for i, k in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = min(45, max(10, len(k) + 2))
    ws.freeze_panes = "C2"
    return ws


wb = Workbook(); wb.remove(wb.active)
notes = wb.create_sheet("Read me")
for line in [
    "DFR agency flight data, Dec 2025 - Nov 2026 (scraped 12 Dec 2026)",
    "",
    "Sources: CityDroneWatch (234 agencies, all vendors), Skydio transparency feeds on ArcGIS (per-flight, 12 months),",
    "BRINC LiveOps dashboards (37, per-flight + outcome tiles), Flock Aerodome dashboards (23, gathered earlier; robots.txt now blocks them).",
    "",
    "Agencies = one row per program. flights_per_year is annualized when the program had fewer than 12 active months.",
    "Summary uses established programs: 6+ active months and 100+ flights in the window.",
    "response_pct_of_stated: share of flights with a stated purpose that were calls / incidents (Skydio purpose text, keyword-classified).",
    "no_dispatch_pct and first_on_scene_pct: BRINC tiles are all-time and depend on officers tagging outcomes, so they run low;",
    "Flock figures are CAD-linked calls over an unstated window. Agencies that tag neither outcome are left blank.",
    "See data/combined/README in the repo for field definitions.",
]:
    notes.append([line])
notes.column_dimensions["A"].width = 130
summary = list(csv.DictReader(open("data/combined/summary.csv")))
sheet(wb, "Summary", summary, list(summary[0].keys()))
rows = list(csv.DictReader(open("data/combined/agency_year.csv")))
sheet(wb, "Agencies", rows, list(rows[0].keys()))
# Monthly flights, wide, from CityDroneWatch
m = defaultdict(dict); months = set()
for r in csv.DictReader(open("data/citydronewatch/monthly.csv")):
    if "2025-01" <= r["month"] <= "2026-12":
        m[r["slug"]][r["month"]] = int(r["flights"]); months.add(r["month"])
months = sorted(months)
ws = wb.create_sheet("Monthly (CityDroneWatch)")
ws.append(["slug"] + months)
for c in ws[1]:
    c.font = Font(bold=True, color="FFFFFF"); c.fill = HEAD
for s in sorted(m, key=lambda s: -sum(m[s].values())):
    ws.append([s] + [m[s].get(k, 0) for k in months])
ws.column_dimensions["A"].width = 45; ws.freeze_panes = "B2"
wb.save("data/combined/dfr_agency_year.xlsx")
print("saved")
