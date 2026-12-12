"""Read the summary stats on Flock Aerodome community DFR dashboards.

Usage: python scrapers/aerodome_stats.py data/dashboards/aerodome_slugs.txt > data/dashboards/aerodome_live.csv
Each line of the slugs file is a subdomain stem such as "aurora.co.us"
(dashboard: https://community.aurora.co.us.aerodome.com/).

NOTE (2026-12-12): Aerodome community dashboards now serve robots.txt "Disallow: /" and a Cloudflare
bot challenge, so this script will (correctly) skip every host. Kept for reference only.

Polite by design: checks robots.txt for every host, skips disallowed pages,
and waits between requests. Needs network access to *.aerodome.com.
"""
import csv, re, sys, time, urllib.robotparser, urllib.request

UA = "dfr-flight-data research script"
DELAY = 3  # seconds between hosts

LABELS = {
    "calls_responded": r"([\d,]+)\s*(?:total\s+)?calls?\s+responded",
    "avg_response_sec": r"([\d.]+)\s*avg(?:erage)?\s+response\s+time",
    "avg_response_reduction_pct": r"([\d.]+)%\s*average\s+reduction",
    "cleared_no_patrol": r"([\d,]+)\s*calls?\s+cleared\s+without",
    "subjects_located": r"([\d,]+)\s*subjects?\s+located",
    "first_on_scene_pct": r"([\d.]+)%\s*first\s+on\s+scene",
}


def allowed(url):
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(re.sub(r"(https://[^/]+).*", r"\1/robots.txt", url))
    try:
        rp.read()
    except Exception:
        return False
    return rp.can_fetch(UA, url)


def text_of(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def main(path):
    w = csv.writer(sys.stdout)
    w.writerow(["slug", "url", "status", *LABELS])
    for slug in [l.strip() for l in open(path) if l.strip() and not l.startswith("#")]:
        url = f"https://community.{slug}.aerodome.com/"
        if not allowed(url):
            w.writerow([slug, url, "robots_disallowed"]); continue
        try:
            t = text_of(url)
        except Exception as e:
            w.writerow([slug, url, f"error: {e.__class__.__name__}"]); continue
        vals = []
        for pat in LABELS.values():
            m = re.search(pat, t, re.I)
            vals.append(m.group(1).replace(",", "") if m else "")
        w.writerow([slug, url, "ok", *vals])
        time.sleep(DELAY)


if __name__ == "__main__":
    main(sys.argv[1])
