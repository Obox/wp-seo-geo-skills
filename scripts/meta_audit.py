#!/usr/bin/env python3
"""Title and meta description audit over a crawl snapshot (crawl.py). Read-only.

  python3 meta_audit.py .wp-seo-geo/crawl-example.com-20261015-1200.json
  python3 meta_audit.py SNAPSHOT --csv rows.csv     # also write one row per page for review

Reports missing, too long or short, duplicate, and multiply-printed titles and descriptions, and, when the snapshot
was taken with --wp, whether each value is stored per page or comes from the suite's template.
"""
import argparse
import csv
import json
from collections import defaultdict

import wsg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot")
    ap.add_argument("--csv")
    args = ap.parse_args()
    snap = wsg.load_json(args.snapshot)

    rows, findings = [], []
    titles, descs = defaultdict(list), defaultdict(list)
    for p in snap["pages"]:
        if p.get("status") != 200 or "title" not in p:
            continue
        robots = ",".join(p.get("robots") or []).lower() + "," + (p.get("x_robots") or "").lower()
        if "noindex" in robots:
            continue
        canon = (p.get("canonical") or [None])[0]
        if canon and wsg.norm(canon) != wsg.norm(p["final_url"]):
            continue  # canonicalized elsewhere: its title does not compete
        t = p.get("title") or ""
        d = (p.get("description") or [""])
        o = p.get("object") or {}
        st = p.get("stored")
        row = {
            "url": p["final_url"], "object": f"{o.get('kind')} {o.get('id')}" if o.get("id") else o.get("kind"), "type": o.get("type"),
            "title": t, "title_chars": len(t), "title_px": wsg.pixel_width(t, 20),
            "description": d[0] if d else "", "description_chars": len(d[0]) if d else 0, "description_count": len(p.get("description") or []),
            "h1": (p.get("h1") or [""])[0],
            "title_source": None if st is None else ("stored" if st.get("title") else "template"),
            "description_source": None if st is None else ("stored" if st.get("description") else ("template" if d and d[0] else "none")),
            "focus_keyword": None if st is None else st.get("focus_keyword"),
        }
        rows.append(row)
        if t:
            titles[t.strip().lower()].append(row["url"])
        if row["description"]:
            descs[row["description"].strip().lower()].append(row["url"])

        u = row["url"]
        if not t:
            findings.append(wsg.finding("high", "Missing title", u, owner="seo-suite", code="title-missing"))
        elif row["title_px"] > 580 or row["title_chars"] > 60:
            findings.append(wsg.finding("medium", "Title likely truncated in results", u, f"{row['title_chars']} chars, ~{row['title_px']}px: {t}", "seo-suite", code="title-long"))
        elif row["title_chars"] < 30:
            findings.append(wsg.finding("low", "Short title (room for a qualifier or brand)", u, f"{row['title_chars']} chars: {t}", "seo-suite", code="title-short"))
        if p.get("title_count", 1) > 1:
            findings.append(wsg.finding("high", "Two <title> tags", u, p["title_count"], "theme", code="title-multiple"))
        if row["description_count"] > 1:
            findings.append(wsg.finding("high", "More than one meta description printed", u, p["description"], "theme", "Turn off the theme's description output (theme adapter)", code="description-multiple"))
        elif not row["description"]:
            findings.append(wsg.finding("medium", "Missing meta description", u, owner="seo-suite", code="description-missing"))
        elif row["description_chars"] > 160:
            findings.append(wsg.finding("low", "Long meta description (truncated in results)", u, f"{row['description_chars']} chars", "seo-suite", code="description-long"))
        elif row["description_chars"] < 70:
            findings.append(wsg.finding("low", "Short meta description", u, f"{row['description_chars']} chars: {row['description']}", "seo-suite", code="description-short"))

    for t, urls in titles.items():
        if len(urls) > 1:
            findings.append(wsg.finding("high", "Duplicate title", urls, t, "seo-suite", "Give each page a distinct title; if they target the same query, merge or canonicalize", code="title-duplicate"))
    for d, urls in descs.items():
        if len(urls) > 1:
            findings.append(wsg.finding("medium", "Duplicate meta description", urls, d[:160], "seo-suite", code="description-duplicate"))

    src = defaultdict(int)
    for r in rows:
        src[f"title:{r['title_source']}"] += 1
        src[f"description:{r['description_source']}"] += 1
    out = {"snapshot": args.snapshot, "pages_checked": len(rows), "sources": dict(src) if snap.get("access") == "wp-cli" else "not measured (snapshot taken without --wp)",
           "findings": wsg.sort_findings(findings), "rows": rows}
    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["url"])
            w.writeheader()
            w.writerows(rows)
        out["csv"] = args.csv
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
