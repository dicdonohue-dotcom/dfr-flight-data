"""List every public Skydio transparency feed on ArcGIS Online, with the organization name.

Usage (from repo root):
    python scrapers/skydio_discover.py data/skydio/feeds.csv [data/citydronewatch/agencies.csv]

Skydio publishes one anonymous, query-only ArcGIS feature service per organization that turns on
its transparency feed, named <org uuid>-production, in the ArcGIS Online org mnhQTdIYDA7UoY2l.
This lists them, reads each service's description ("Feature service for <organization>"), and
counts distinct flights in the 12-month window. Output columns match what skydio_arcgis.py reads
(slug, name, feed_url), plus whether CityDroneWatch already covers the feed.
No flight rows or personal fields are read here.
"""
import csv, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = "dfr-flight-data research script (+https://github.com/dicdonohue-dotcom/dfr-flight-data)"
ROOT = "https://services7.arcgis.com/mnhQTdIYDA7UoY2l/arcgis/rest/services"
DELAY = 0.5
WHERE = "takeoff >= TIMESTAMP '2025-12-01 00:00:00' AND takeoff < TIMESTAMP '2026-12-01 00:00:00'"


def get(url, **params):
    params["f"] = "json"
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": UA})
    d = json.loads(urllib.request.urlopen(req, timeout=60).read())
    time.sleep(DELAY)
    return d


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def probe(n):
    org = n[: -len("-production")]
    base = f"{ROOT}/{n}/FeatureServer"
    desc = get(base).get("serviceDescription") or ""
    name = re.sub(r"^Feature service for\s*", "", desc).strip() or org
    layer = base + "/0"
    n12 = get(layer + "/query", where=WHERE, returnDistinctValues="true", outFields="flight_id",
              returnCountOnly="true").get("count", "")
    nall = get(layer + "/query", where="1=1", returnDistinctValues="true", outFields="flight_id",
               returnCountOnly="true").get("count", "")
    return org, name, layer, n12, nall


def main(out, cdw_csv=None):
    """Resumable: feeds already in the output file are skipped. Three workers, each pausing between calls."""
    known = {}
    if cdw_csv:
        for r in csv.DictReader(open(cdw_csv)):
            m = re.search(r"/([0-9a-f-]{36})-production/", r.get("feed_url") or "")
            if m:
                known[m.group(1)] = r["slug"]
    names = [s["name"] for s in get(ROOT)["services"] if s["name"].endswith("-production")]
    done = set()
    if os.path.exists(out) and os.path.getsize(out):
        done = {r["org_id"] for r in csv.DictReader(open(out))}
    todo = [n for n in names if n[: -len("-production")] not in done]
    print(f"{len(names)} production feeds, {len(todo)} to probe", file=sys.stderr)
    f = open(out, "a", newline="")
    w = csv.writer(f)
    if not done:
        w.writerow(["slug", "name", "org_id", "feed_url", "flights_12mo", "flights_all", "on_citydronewatch"])
    with ThreadPoolExecutor(3) as ex:
        futs = {ex.submit(probe, n): n for n in todo}
        for i, fu in enumerate(as_completed(futs)):
            try:
                org, name, layer, n12, nall = fu.result()
            except Exception as e:
                print(f"{futs[fu]}: {e}", file=sys.stderr); continue
            w.writerow([known.get(org) or slugify(name), name, org, layer, n12, nall, "yes" if org in known else "no"])
            f.flush()
            print(f"{i+1}/{len(todo)} {name}: {n12} / {nall}", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:])
