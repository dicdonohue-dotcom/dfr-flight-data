"""Pull every agency's month-by-month flight counts, purpose mix and durations from CityDroneWatch.

Usage (from repo root):
    python scrapers/citydronewatch_monthly.py data/citydronewatch

Writes three CSVs into the output folder:
    agencies.csv  one row per agency: name, place, record source, first/last flight, total,
                  median and p90 airborne minutes, published feed URL (Skydio ArcGIS where shown)
    monthly.csv   slug, month (YYYY-MM), flights
    purposes.csv  slug, purpose class, flights, share (whole record, as CityDroneWatch classes it)

CityDroneWatch (Korvid Labs) republishes agency flight records from Skydio transparency feeds,
Flock Aerodome, Airdata, BRINC, CAPE and DroneSense. Its robots.txt allows all generic agents and
its llms.txt documents the plain-text (index.md) and JSON (flights/index.json) versions used here.
Checks robots.txt and waits between requests.
"""
import csv, json, os, re, sys, time, urllib.robotparser, urllib.request

UA = "dfr-flight-data research script (+https://github.com/dicdonohue-dotcom/dfr-flight-data)"
BASE = "https://citydronewatch.com"
DELAY = 1.5


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")


def num(s):
    return s.replace(",", "") if s else ""


def platform_of(feed_url, source_text=""):
    """Name the vendor from the published feed's host (the source sentence is not reliable)."""
    host = (feed_url.split("/")[2] if "//" in feed_url else "").lower()
    for key, label in [("aerodome", "Flock Aerodome"), ("brincdrones", "BRINC"), ("dronesense", "DroneSense"),
                       ("airdata", "Airdata"), ("motorolasolutions", "Motorola (CAPE)"), ("services7.arcgis.com", "Skydio"),
                       ("arcgis", "Agency ArcGIS"),
                       ("data.sf.gov", "City open data")]:
        if key in host:
            return label
    return source_text


def parse_md(md):
    out = {}
    m = re.search(r"^# (.+?) drone flights", md, re.M)
    out["name"] = m.group(1) if m else ""
    m = re.search(r"^(.+?)\. Source: (.+?), retrieved", md, re.M)
    out["place"], out["source_text"] = (m.group(1), m.group(2)) if m else ("", "")
    m = re.search(r"Source query: (\S+)", md)
    out["platform"] = platform_of(m.group(1) if m else "", out["source_text"])
    m = re.search(r"Median airborne: ([\d.]+) min", md)
    out["median_airborne_min"] = m.group(1) if m else ""
    m = re.search(r"90th percentile: ([\d.]+) min", md)
    out["p90_airborne_min"] = m.group(1) if m else ""
    m = re.search(r"Total airborne: ([\d,]+) hours", md)
    out["total_airborne_hours"] = num(m.group(1)) if m else ""
    m = re.search(r"Source query: (\S+)", md)
    out["feed_url"] = m.group(1) if m else ""
    purposes = []
    sec = re.search(r"## Purpose classes\n(.*?)(?:\n## |\Z)", md, re.S)
    if sec:
        for cls, n, share in re.findall(r"^\| ([^|]+?) \| ([\d,]+) \| (\d+)% \|", sec.group(1), re.M):
            purposes.append((cls, num(n), share))
    return out, purposes


def agency_slugs():
    txt = get(BASE + "/llms.txt")
    sec = re.search(r"## Agencies\n(.*?)\n## ", txt, re.S).group(1)
    return re.findall(r"citydronewatch\.com/agency/([^/]+)/\)", sec)


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(get(BASE + "/robots.txt").splitlines())  # fetch with our UA; the default urllib UA is refused
    slugs = agency_slugs()
    print(f"{len(slugs)} agencies", file=sys.stderr)
    fa = open(os.path.join(outdir, "agencies.csv"), "w", newline="")
    fm = open(os.path.join(outdir, "monthly.csv"), "w", newline="")
    fp = open(os.path.join(outdir, "purposes.csv"), "w", newline="")
    cols = ["slug", "name", "place", "platform", "first", "last", "latest_full_month", "total_flights",
            "has_duration", "median_airborne_min", "p90_airborne_min", "total_airborne_hours", "timezone",
            "feed_url", "source_text"]
    wa = csv.DictWriter(fa, cols); wa.writeheader()
    wm = csv.writer(fm); wm.writerow(["slug", "month", "flights"])
    wp = csv.writer(fp); wp.writerow(["slug", "purpose_class", "flights", "share_pct"])
    for i, slug in enumerate(slugs):
        md_url = f"{BASE}/agency/{slug}/index.md"
        js_url = f"{BASE}/agency/{slug}/flights/index.json"
        if not (rp.can_fetch(UA, md_url) and rp.can_fetch(UA, js_url)):
            print(f"{slug}: robots disallowed", file=sys.stderr); continue
        try:
            info, purposes = parse_md(get(md_url)); time.sleep(DELAY)
            idx = json.loads(get(js_url)); time.sleep(DELAY)
        except Exception as e:
            print(f"{slug}: {e}", file=sys.stderr); continue
        info.update(slug=slug, first=idx.get("first", ""), last=idx.get("last", ""),
                    latest_full_month=idx.get("latest_full", ""), total_flights=idx.get("total", ""),
                    has_duration=idx.get("has_duration", ""), timezone=idx.get("tz", ""))
        wa.writerow({k: info.get(k, "") for k in cols})
        for m in idx.get("months", []):
            wm.writerow([slug, m["m"], m["n"]])
        for p in purposes:
            wp.writerow([slug, *p])
        for f in (fa, fm, fp):
            f.flush()
        print(f"{i+1}/{len(slugs)} {slug} {info['platform']} {info['total_flights']}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/citydronewatch")
