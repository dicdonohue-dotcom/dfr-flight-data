"""Combine every scraped source into one row per agency for Dec 2025 - Nov 2026, mapped to calculator inputs.

Usage (from repo root): python analysis/build_agency_year.py
Reads data/citydronewatch, data/brinc, data/skydio (cdw + extra), data/dashboards/aerodome.csv.
Writes data/combined/agency_year.csv and data/combined/summary.csv (medians and quartiles of each input).

Calculator inputs and where each comes from:
  flights_per_year     Skydio feed (distinct flights in window) > BRINC flight list > CityDroneWatch monthly
                       counts. Agencies with fewer than 12 active months are also annualized.
  response_flights_pct share of flights whose stated purpose is a call / incident (Skydio purposes only),
                       a proxy for "calls answered" = flights_per_year x response_flights_pct
  median_airborne_min  Skydio feed or CityDroneWatch; BRINC average
  no_dispatch_pct      BRINC "avoided dispatch" / total flights; Flock "cleared without patrol" / calls
  first_on_scene_pct   BRINC "first on scene" / total flights; Flock dashboard first-on-scene %
  drone_response_sec   Flock dashboards only (no other platform publishes it)
"""
import csv, os, re, statistics
from collections import defaultdict

WIN = ("2025-12", "2026-11")
OUT = "data/combined"


def rd(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


TRAIN = re.compile(r"train|test|demo|public relation|maint|calibrat|practice|exercise|education", re.I)
EVENT = re.compile(r"event|parade|festival|game", re.I)
PATROL = re.compile(r"patrol|overwatch|area check|proactive|assist|support|special operation|pre-?plan|planned|"
                    r"mapping|photo|scene documentation|reconstruct|investigation follow", re.I)
UNKNOWN = re.compile(r"^(\(blank\)|not stated|other|none|n/?a|unknown|information only)?$", re.I)


def purpose_class(p):
    p = (p or "").strip()
    if UNKNOWN.match(p):
        return "not_stated"
    if TRAIN.search(p):
        return "training"
    if EVENT.search(p):
        return "event"
    if PATROL.search(p) and not re.search(r"call|dfr|first responder|911|emergenc", p, re.I):
        return "patrol_support"
    return "response"


def state_of(place):
    return place.rsplit(", ", 1)[-1] if ", " in place else ""


def main():
    os.makedirs(OUT, exist_ok=True)
    cdw = {r["slug"]: r for r in rd("data/citydronewatch/agencies.csv")}
    cdw_months = defaultdict(dict)
    for r in rd("data/citydronewatch/monthly.csv"):
        cdw_months[r["slug"]][r["month"]] = int(r["flights"])

    # Skydio per-flight rows: CityDroneWatch-listed feeds and the extra feeds found by skydio_discover.py
    sky = defaultdict(lambda: {"n": 0, "months": set(), "durs": [], "cls": defaultdict(int)})
    for path in ("data/skydio/cdw/flights.csv", "data/skydio/extra/flights.csv"):
        for r in rd(path):
            s = sky[r["slug"]]
            s["n"] += 1
            s["months"].add(r["takeoff_utc"][:7])
            d = fnum(r["airborne_min"])
            if d is not None and d > 0:
                s["durs"].append(d)
            s["cls"][purpose_class(r["purpose"])] += 1
    sky_names = {r["slug"]: r for r in rd("data/skydio/extra/summary.csv")}
    feeds = {r["slug"]: r for r in rd("data/skydio/feeds.csv")}

    rows = {}

    def base(key, name, state, platform, source):
        return rows.setdefault(key, {"key": key, "name": name, "state": state, "platform": platform,
                                     "sources": source})

    for slug, a in cdw.items():
        b = base(slug, a["name"], state_of(a["place"]), a["platform"], "CityDroneWatch")
        m = {k: v for k, v in cdw_months[slug].items() if WIN[0] <= k <= WIN[1]}
        b["flights_12mo"] = sum(m.values())
        b["active_months"] = sum(1 for v in m.values() if v > 0)
        b["median_airborne_min"] = a["median_airborne_min"]
        b["record_first"] = a["first"]
        b["dashboard_or_feed"] = a["feed_url"]

    for slug, s in sky.items():
        if not s["n"]:
            continue
        if slug not in rows:
            f = feeds.get(slug, {})
            base(slug, f.get("name") or sky_names.get(slug, {}).get("name", slug), "", "Skydio", "Skydio feed")
            rows[slug]["dashboard_or_feed"] = f.get("feed_url", "")
        b = rows[slug]
        if "Skydio feed" not in b["sources"]:
            b["sources"] += "; Skydio feed"
        b["flights_12mo"] = s["n"]
        b["active_months"] = len(s["months"])
        if s["durs"]:
            b["median_airborne_min"] = round(statistics.median(s["durs"]), 1)
        stated = s["n"] - s["cls"]["not_stated"]
        b["purpose_stated_pct"] = round(100 * stated / s["n"], 1)
        if stated:
            for c in ("response", "patrol_support", "training", "event"):
                b[f"{c}_pct_of_stated"] = round(100 * s["cls"][c] / stated, 1)

    # BRINC: match the 3 CityDroneWatch-listed BRINC agencies by dashboard URL, else new rows
    by_url = {r.get("dashboard_or_feed", "").lower().rstrip("/"): k for k, r in rows.items()}
    for r in rd("data/brinc/summary.csv"):
        if "training" in r["slug"].lower():
            continue  # vendor training tenant, not an agency
        key = by_url.get(r["dashboard_url"].lower().rstrip("/")) or "brinc-" + r["slug"].lower()
        nm = r["name"]
        st = nm.rsplit(", ", 1)[-1] if re.search(r", [A-Z]{2}\s*$", nm) else ""
        b = base(key, nm, st, "BRINC", "BRINC dashboard")
        if "BRINC dashboard" not in b["sources"]:
            b["sources"] += "; BRINC dashboard"
        b["dashboard_or_feed"] = r["dashboard_url"]
        if int(r["flights_12mo"] or 0) > 0:
            b["flights_12mo"] = int(r["flights_12mo"])
            b["active_months"] = int(r["months_with_flights_12mo"])
        b.setdefault("median_airborne_min", "")
        avg = fnum(r["avg_flight_min"])
        b["avg_airborne_min"] = avg if avg is not None and avg < 120 else ""  # one feed averages 1,135 min: bad data
        # An agency that tags neither outcome is not tracking them; leave blank rather than report 0%.
        if fnum(r["first_on_scene"]) or fnum(r["avoided_dispatch"]):
            b["no_dispatch_pct"] = r["avoided_dispatch_pct"]
            b["first_on_scene_pct"] = r["first_on_scene_pct"]
        b["outcome_basis"] = f"BRINC all-time tiles, {r['total_flights']} flights"

    # Flock Aerodome dashboard stats gathered earlier (robots.txt now blocks re-scraping)
    for r in rd("data/dashboards/aerodome.csv"):
        host = re.sub(r"https?://", "", r["dashboard_url"]).strip("/")
        key = next((k for k, v in rows.items() if host and host in (v.get("dashboard_or_feed") or "")), None)
        if not key:
            key = "flock-" + host.split(".")[1]
            base(key, r["agency"], r["state"], "Flock Aerodome", "Flock dashboard")
        b = rows[key]
        if "Flock dashboard" not in b["sources"]:
            b["sources"] += "; Flock dashboard"
        calls = fnum(r["calls_responded"])
        b["drone_response_sec"] = r["avg_response_sec"]
        b["first_on_scene_pct"] = r["first_on_scene_pct"]
        if calls and calls >= 25 and fnum(r["cleared_no_patrol"]) is not None:
            b["no_dispatch_pct"] = round(100 * fnum(r["cleared_no_patrol"]) / calls, 1)
        b["calls_responded_dashboard"] = r["calls_responded"]
        b["outcome_basis"] = f"Flock dashboard, {r['calls_responded']} CAD calls, window not stated"

    out = []
    for b in rows.values():
        n, am = b.get("flights_12mo") or 0, b.get("active_months") or 0
        if n == 0 and not b.get("first_on_scene_pct"):
            continue
        b["flights_per_year"] = round(n * 12 / am) if am and am < 12 else n
        rp = fnum(b.get("response_pct_of_stated"))
        b["est_calls_answered"] = round(b["flights_per_year"] * rp / 100) if rp is not None else ""
        out.append(b)
    out.sort(key=lambda b: -(b.get("flights_per_year") or 0))
    cols = ["key", "name", "state", "platform", "sources", "flights_12mo", "active_months", "flights_per_year",
            "median_airborne_min", "avg_airborne_min", "purpose_stated_pct", "response_pct_of_stated",
            "patrol_support_pct_of_stated", "training_pct_of_stated", "event_pct_of_stated", "est_calls_answered",
            "no_dispatch_pct", "first_on_scene_pct", "drone_response_sec", "calls_responded_dashboard",
            "outcome_basis", "record_first", "dashboard_or_feed"]
    with open(f"{OUT}/agency_year.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); w.writerows(out)

    # Summary of each calculator input across agencies (programs with 6+ active months and 100+ flights)
    est = [b for b in out if (b.get("active_months") or 0) >= 6 and (b.get("flights_12mo") or 0) >= 100]
    def stats(field, pool, min_n=1, filt=None):
        v = [fnum(b.get(field)) for b in pool if (filt is None or filt(b))]
        v = sorted(x for x in v if x is not None)
        if len(v) < min_n:
            return [field, len(v), "", "", "", "", ""]
        q = statistics.quantiles(v, n=4) if len(v) >= 4 else [v[0], statistics.median(v), v[-1]]
        return [field, len(v), round(q[0], 1), round(statistics.median(v), 1), round(q[2], 1), round(v[0], 1), round(v[-1], 1)]
    with open(f"{OUT}/summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["input", "agencies", "p25", "median", "p75", "min", "max"])
        w.writerow(stats("flights_per_year", est))
        w.writerow(stats("median_airborne_min", est))
        w.writerow(stats("avg_airborne_min", est))
        w.writerow(stats("response_pct_of_stated", est, filt=lambda b: (fnum(b.get("purpose_stated_pct")) or 0) >= 50))
        w.writerow(stats("est_calls_answered", est, filt=lambda b: (fnum(b.get("purpose_stated_pct")) or 0) >= 50))
        w.writerow(stats("no_dispatch_pct", out))
        w.writerow(stats("first_on_scene_pct", out))
        w.writerow(stats("drone_response_sec", out))
    print(f"{len(out)} agencies; {len(est)} established programs (6+ months, 100+ flights)")
    from collections import Counter
    print(Counter(b["platform"] for b in out))
    print(open(f"{OUT}/summary.csv").read())


if __name__ == "__main__":
    main()
