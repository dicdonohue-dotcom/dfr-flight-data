"""Pull BRINC LiveOps DFR transparency dashboard data for every listed agency.

Usage (from repo root):
    python scrapers/brinc_liveops.py data/brinc

Dashboards live at https://dashboard.liveops.brincdrones.com/<slug>; the slugs come from that
site's sitemap.xml. Each dashboard page calls two public JSON endpoints, which this script reads:
    https://liveops.brincdrones.com/api/organizations/<slug>                  agency name
    https://api.liveops.brincdrones.com/dfr/missions/aggregate?slug=<slug>    all-time summary tiles
    https://api.liveops.brincdrones.com/dfr/missions/list?slug=<slug>&limit=100&offset=N
                                                                               one row per flight
Writes:
    summary.csv  one row per agency: the dashboard's summary tiles (all-time) plus 12-month counts
    flights.csv  one row per flight: slug, flight id, takeoff (UTC), airborne seconds, call types
                 (the signed GPS-track URL is dropped)
    call_types.csv  slug, call type, missions (all-time, as the dashboard shows them)
robots.txt on both dashboard hosts allows everything; requests are spaced out anyway.
"""
import csv, datetime as dt, json, os, re, sys, time, urllib.parse, urllib.request

UA = "dfr-flight-data research script (+https://github.com/dicdonohue-dotcom/dfr-flight-data)"
DASH = "https://dashboard.liveops.brincdrones.com"
API = "https://api.liveops.brincdrones.com/dfr/missions"
ORG = "https://liveops.brincdrones.com/api/organizations"
DELAY = 1.0
WINDOW_START = "2025-12-01"  # 12 full months: Dec 2025 - Nov 2026
WINDOW_END = "2026-12-01"


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    data = json.loads(urllib.request.urlopen(req, timeout=60).read())
    time.sleep(DELAY)
    return data


def slugs():
    req = urllib.request.Request(DASH + "/sitemap.xml", headers={"User-Agent": UA})
    xml = urllib.request.urlopen(req, timeout=30).read().decode()
    out = []
    for loc in re.findall(r"<loc>([^<]+)</loc>", xml):
        s = urllib.parse.unquote(loc.replace("&apos;", "'").split(DASH + "/", 1)[-1]).strip("/")
        if s:
            out.append(s)
    return out


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    fs = open(os.path.join(outdir, "summary.csv"), "w", newline="")
    ff = open(os.path.join(outdir, "flights.csv"), "w", newline="")
    fc = open(os.path.join(outdir, "call_types.csv"), "w", newline="")
    cols = ["slug", "name", "dashboard_url", "total_flights", "first_flight", "last_flight",
            "flights_12mo", "months_with_flights_12mo", "airborne_hours_12mo", "avg_flight_min",
            "first_on_scene", "first_on_scene_pct", "avoided_dispatch", "avoided_dispatch_pct",
            "assisted_arrests", "objects_located", "avg_mission_first_on_scene_min", "missions_with_call_type",
            "top_call_type"]
    ws = csv.DictWriter(fs, cols); ws.writeheader()
    wf = csv.writer(ff); wf.writerow(["slug", "flight_id", "takeoff_utc", "airborne_s", "call_types"])
    wc = csv.writer(fc); wc.writerow(["slug", "call_type", "missions"])
    for slug in slugs():
        q = urllib.parse.quote(slug)
        try:
            org = get_json(f"{ORG}/{q}")
            agg = get_json(f"{API}/aggregate?slug={q}").get("data") or {}
        except Exception as e:
            print(f"{slug}: {e}", file=sys.stderr); continue
        rows, offset = [], 0
        while True:
            try:
                page = get_json(f"{API}/list?slug={q}&limit=100&offset={offset}")
            except Exception as e:
                print(f"{slug} list@{offset}: {e}", file=sys.stderr); break
            batch = page.get("data") or []
            rows += batch
            offset += len(batch)
            if not batch or offset >= (page.get("total") or 0):
                break
        months, secs = set(), 0.0
        n12 = 0
        for r in rows:
            ctypes = sorted({m.get("call_type") or "" for m in (r.get("missions") or {}).values()} - {""})
            wf.writerow([slug, r.get("flight_id"), r.get("start_time"), r.get("flight_time"), "; ".join(ctypes)])
            t = (r.get("start_time") or "")[:10]
            if WINDOW_START <= t < WINDOW_END:
                n12 += 1; months.add(t[:7]); secs += float(r.get("flight_time") or 0)
        ct = agg.get("callTypeCounts") or {}
        for k, v in sorted(ct.items(), key=lambda kv: -kv[1]):
            wc.writerow([slug, k, v])
        total = agg.get("totalFlights") or 0
        times = sorted(r.get("start_time") or "" for r in rows if r.get("start_time"))
        pct = lambda n: round(100 * n / total, 1) if total and n is not None else ""
        ws.writerow({
            "slug": slug, "name": org.get("name", ""), "dashboard_url": f"{DASH}/{q}",
            "total_flights": total, "first_flight": times[0][:10] if times else "",
            "last_flight": times[-1][:10] if times else "",
            "flights_12mo": n12, "months_with_flights_12mo": len(months),
            "airborne_hours_12mo": round(secs / 3600, 1),
            "avg_flight_min": round(agg["averageFlightDuration_min"], 1) if agg.get("averageFlightDuration_min") else "",
            "first_on_scene": agg.get("totalFirstOnScene"), "first_on_scene_pct": pct(agg.get("totalFirstOnScene")),
            "avoided_dispatch": agg.get("totalAvoidedDispatch"), "avoided_dispatch_pct": pct(agg.get("totalAvoidedDispatch")),
            "assisted_arrests": agg.get("totalAssistedArrests"), "objects_located": agg.get("totalObjectsLocated"),
            "avg_mission_first_on_scene_min": round(agg["averageMissionFirstOnScene_min"], 1) if agg.get("averageMissionFirstOnScene_min") else "",
            "missions_with_call_type": sum(ct.values()), "top_call_type": next(iter(sorted(ct, key=lambda k: -ct[k])), ""),
        })
        for f in (fs, ff, fc):
            f.flush()
        print(f"{slug}: {org.get('name')} total={total} listed={len(rows)} 12mo={n12}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/brinc")
