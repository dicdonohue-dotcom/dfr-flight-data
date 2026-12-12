"""Pull 12 months of flights from each agency's Skydio transparency feed (ArcGIS Online).

Usage (from repo root, after citydronewatch_monthly.py):
    python scrapers/skydio_arcgis.py data/citydronewatch/agencies.csv data/skydio

Skydio transparency dashboards (cloud.skydio.com/dashboard/<org id>) draw from a public ArcGIS
feature layer per agency, e.g.
    https://services7.arcgis.com/mnhQTdIYDA7UoY2l/arcgis/rest/services/<org id>-production/FeatureServer/0
The feed URLs come from CityDroneWatch's agency pages, so only agencies with a published feed
are queried. Each feature is a flight segment; segments are merged by flight_id.

Only flight_id, takeoff, landing and flight_purpose are requested. The layer also carries
pilot e-mail, description and serial fields; those are never requested or stored.

Writes:
    flights.csv  slug, flight_id, takeoff_utc, airborne_min, purpose (12-month window)
    summary.csv  slug, flights_12mo, months_with_flights, median/mean airborne min, purpose shares
"""
import csv, datetime as dt, json, os, statistics, sys, time, urllib.parse, urllib.request
from collections import Counter

UA = "dfr-flight-data research script (+https://github.com/dicdonohue-dotcom/dfr-flight-data)"
DELAY = 1.0
START, END = "2025-12-01 00:00:00", "2026-12-01 00:00:00"  # Dec 2025 - Nov 2026, UTC
PAGE = 2000


def query(feed, **params):
    params.setdefault("f", "json")
    url = feed.rstrip("/") + "/query?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    d = json.loads(urllib.request.urlopen(req, timeout=90).read())
    time.sleep(DELAY)
    if "error" in d:
        raise RuntimeError(d["error"])
    return d


def flights(feed):
    where = f"takeoff >= TIMESTAMP '{START}' AND takeoff < TIMESTAMP '{END}'"
    merged, offset = {}, 0
    while True:
        d = query(feed, where=where, outFields="flight_id,takeoff,landing,flight_purpose",
                  returnGeometry="false", orderByFields="ObjectId", resultOffset=offset,
                  resultRecordCount=PAGE)
        feats = d.get("features", [])
        for f in feats:
            a = f["attributes"]
            fid = a.get("flight_id")
            if not fid or not a.get("takeoff"):
                continue
            m = merged.setdefault(fid, {"takeoff": a["takeoff"], "landing": a.get("landing"), "purpose": ""})
            m["takeoff"] = min(m["takeoff"], a["takeoff"])
            if a.get("landing"):
                m["landing"] = max(m["landing"] or 0, a["landing"])
            m["purpose"] = m["purpose"] or (a.get("flight_purpose") or "").strip()
        offset += len(feats)
        if not feats or not d.get("exceededTransferLimit"):
            break
    return merged


def main(agencies_csv, outdir):
    os.makedirs(outdir, exist_ok=True)
    ff = open(os.path.join(outdir, "flights.csv"), "w", newline="")
    fs = open(os.path.join(outdir, "summary.csv"), "w", newline="")
    wf = csv.writer(ff); wf.writerow(["slug", "flight_id", "takeoff_utc", "airborne_min", "purpose"])
    cols = ["slug", "name", "feed_url", "flights_12mo", "months_with_flights", "median_airborne_min",
            "mean_airborne_min", "airborne_hours_12mo", "purpose_not_stated_pct", "top_purposes"]
    ws = csv.DictWriter(fs, cols); ws.writeheader()
    rows = [r for r in csv.DictReader(open(agencies_csv)) if "arcgis" in (r.get("feed_url") or "")]
    print(f"{len(rows)} agencies with a Skydio ArcGIS feed", file=sys.stderr)
    for r in rows:
        try:
            fl = flights(r["feed_url"])
        except Exception as e:
            print(f"{r['slug']}: {e}", file=sys.stderr); continue
        durs, months, purp = [], set(), Counter()
        for fid, m in sorted(fl.items(), key=lambda kv: kv[1]["takeoff"]):
            t = dt.datetime.fromtimestamp(m["takeoff"] / 1000, dt.timezone.utc)
            mins = round((m["landing"] - m["takeoff"]) / 60000, 2) if m["landing"] and m["landing"] > m["takeoff"] else ""
            if mins != "" and mins < 24 * 60:
                durs.append(mins)
            months.add(t.strftime("%Y-%m")); purp[m["purpose"] or "(blank)"] += 1
            wf.writerow([r["slug"], fid, t.strftime("%Y-%m-%dT%H:%M:%SZ"), mins, m["purpose"]])
        n = len(fl)
        ws.writerow({
            "slug": r["slug"], "name": r["name"], "feed_url": r["feed_url"], "flights_12mo": n,
            "months_with_flights": len(months),
            "median_airborne_min": round(statistics.median(durs), 1) if durs else "",
            "mean_airborne_min": round(statistics.mean(durs), 1) if durs else "",
            "airborne_hours_12mo": round(sum(durs) / 60, 1) if durs else "",
            "purpose_not_stated_pct": round(100 * purp["(blank)"] / n, 1) if n else "",
            "top_purposes": "; ".join(f"{k} {round(100*v/n)}%" for k, v in purp.most_common(4)) if n else "",
        })
        ff.flush(); fs.flush()
        print(f"{r['slug']}: {n} flights in window", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "data/skydio")
