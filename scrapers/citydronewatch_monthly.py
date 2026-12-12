"""Pull month-by-month flight counts per agency from CityDroneWatch's plain-text agency pages.

Usage: python scrapers/citydronewatch_monthly.py data/dashboards/cdw_index_ann.csv > data/dashboards/monthly_all.csv
CityDroneWatch (Korvid Labs) republishes agency flight records from Skydio, Flock Aerodome,
Airdata, BRINC, CAPE and DroneSense. Each agency page has an index.md version.

Checks robots.txt and waits between requests. Needs network access to citydronewatch.com.
The month-table regex is a best guess at the index.md layout; check the first few rows.
"""
import csv, re, sys, time, urllib.robotparser, urllib.request

UA = "dfr-flight-data research script"
BASE = "https://citydronewatch.com"
DELAY = 3
MONTH = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(20\d\d)\D{1,10}?([\d,]+)\b")


def main(index_csv):
    rp = urllib.robotparser.RobotFileParser(BASE + "/robots.txt"); rp.read()
    w = csv.writer(sys.stdout); w.writerow(["slug", "month", "flights"])
    for row in csv.DictReader(open(index_csv)):
        url = f"{BASE}/agency/{row['slug']}/index.md"
        if not rp.can_fetch(UA, url):
            continue
        try:
            t = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read().decode()
        except Exception as e:
            print(f"{row['slug']}: {e}", file=sys.stderr); continue
        seen = set()
        for mon, yr, n in MONTH.findall(t):
            if (mon, yr) in seen: continue
            seen.add((mon, yr)); w.writerow([row["slug"], f"{mon} {yr}", n.replace(",", "")])
        time.sleep(DELAY)


if __name__ == "__main__":
    main(sys.argv[1])
