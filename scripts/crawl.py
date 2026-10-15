#!/usr/bin/env python3
"""Take a read-only snapshot of a WordPress site: robots.txt, sitemap, and a sample of rendered pages.

  python3 crawl.py https://example.com                       # URL only, up to 100 sitemap URLs
  python3 crawl.py https://example.com --limit 300 --workers 2 --delay 0.5
  python3 crawl.py https://example.com --urls urls.txt       # crawl a fixed list instead of the sitemap
  python3 crawl.py https://example.com --wp "wp --path=/srv/site"   # adds object IDs, stored SEO meta, settings, inventory

Writes .wp-seo-geo/crawl-<host>-<YYYYMMDD-HHMM>.json and prints its path. The snapshot is the input for
site_audit.py, meta_audit.py, link_graph.py, keyword_map.py, and drift.py (a snapshot is also a drift baseline).
"""
import argparse
import base64
import hashlib
import json
import sys
import time

import wsg
from fetch import fetch


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--urls", help="file with one URL per line")
    ap.add_argument("--wp", help='WP-CLI prefix, e.g. "wp --path=/srv/site" or "wp --ssh=user@host/path"')
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--delay", type=float, default=0.0, help="seconds to wait before each request (per worker)")
    ap.add_argument("--out", help="output path (default .wp-seo-geo/crawl-<host>-<time>.json)")
    args = ap.parse_args()

    base = wsg.base_of(args.url)
    home = base + "/"
    snap = {"tool": "crawl.py", "version": 1, "base": base, "taken": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "access": "wp-cli" if args.wp else "url"}

    rb = fetch(base + "/robots.txt")
    snap["robots_txt"] = {"status": rb["status"], "final_url": rb["url"], "body": rb["body"][:20000] if rb["status"] == 200 else None,
                          "sha1": hashlib.sha1(rb["body"].encode()).hexdigest() if rb["status"] == 200 else None}

    sm = wsg.sitemap_discover(base, snap["robots_txt"]["body"])
    snap["sitemap"] = {k: sm[k] for k in ("index", "source", "children", "unlisted")}
    snap["sitemap"]["url_count"] = len(sm["urls"])
    snap["sitemap_urls"] = sm["urls"]

    if args.wp:
        try:
            snap["settings"] = wsg.run_php(args.wp, "wp_object.php", "settings")
            inv = wsg.run_php(args.wp, "wp_object.php", "inventory")
            snap["inventory"] = inv["rows"]
            snap["inventory_truncated"] = inv.get("truncated")
        except RuntimeError as e:
            snap["wp_error"] = str(e)

    if args.urls:
        urls = [l.strip() for l in open(args.urls) if l.strip() and not l.startswith("#")]
    else:
        urls = sm["urls"] or [home]
        if home not in urls and wsg.norm(home) not in {wsg.norm(u) for u in urls}:
            urls = [home] + urls
        if snap.get("inventory"):
            known = {wsg.norm(u) for u in urls}
            extra = [r["url"] for r in snap["inventory"] if r["url"] and wsg.norm(r["url"]) not in known
                     and (r["kind"] == "post" or r.get("count", 0) > 0)]
            snap["published_not_in_sitemap"] = extra
            urls = urls + extra
    sample = wsg.sample_urls(urls, args.limit, home)
    snap["sampled"] = len(sample)
    snap["sample_truncated"] = len(urls) > len(sample)

    def progress(i, n):
        if i % 10 == 0 or i == n:
            sys.stderr.write(f"\r  crawled {i}/{n}")
    snap["pages"] = wsg.crawl(sample, workers=args.workers, delay=args.delay, progress=progress)
    sys.stderr.write("\n")
    in_sm = {wsg.norm(u) for u in sm["urls"]}
    for p in snap["pages"]:
        p["in_sitemap"] = wsg.norm(p["url"]) in in_sm

    if args.wp and "wp_error" not in snap:
        final = [p.get("final_url") or p["url"] for p in snap["pages"]]
        try:
            objs = wsg.run_php(args.wp, "wp_object.php", "resolve", "b64:" + base64.b64encode("\n".join(final).encode()).decode())["objects"]
        except RuntimeError as e:
            objs, snap["wp_error"] = {}, str(e)
        for p, f in zip(snap["pages"], final):
            p["object"] = objs.get(f)
        stored = wsg.stored_meta(args.wp, [p["object"] for p in snap["pages"] if p.get("object")])
        if "error" in stored:
            snap["stored_meta_error"] = stored["error"]
        else:
            for p in snap["pages"]:
                o = p.get("object") or {}
                if (o.get("kind"), o.get("id")) in stored:
                    p["stored"] = stored[(o["kind"], o["id"])]

    path = args.out or wsg.save_json(snap, "crawl", base)
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(snap, fh, indent=2, ensure_ascii=False)
    ok = sum(1 for p in snap["pages"] if p.get("status") == 200)
    print(json.dumps({"snapshot": str(path), "pages": len(snap["pages"]), "ok": ok, "sitemap": snap["sitemap"]["index"],
                      "sitemap_urls": snap["sitemap"]["url_count"], "sample_truncated": snap["sample_truncated"],
                      "wp": args.wp is not None and "wp_error" not in snap, "warnings": [snap[k] for k in ("wp_error", "stored_meta_error") if k in snap]}, indent=2))


if __name__ == "__main__":
    main()
