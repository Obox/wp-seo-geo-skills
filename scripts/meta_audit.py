#!/usr/bin/env python3
"""Title and meta description audit over a crawl snapshot (crawl.py). Read-only.

  python3 meta_audit.py .wp-seo-geo/crawl-example.com-20261015-1200.json
  python3 meta_audit.py SNAPSHOT --csv rows.csv     # also write one row per page for review
  python3 meta_audit.py SNAPSHOT --gsc pages.csv    # + low click-through pages from a Search Console export

Reports missing, too long or short, duplicate, and multiply-printed titles and descriptions, and, when the snapshot
was taken with --wp, whether each value is stored per page or comes from the suite's template.

--gsc takes a Search Console Pages export (page, clicks, impressions, position) or a Queries+Pages export. Pages whose
click-through rate is under half of a typical rate for their position are listed as rewrite candidates. The typical
rates are a rough industry curve (Estimated), not a measurement of this site.
"""
import argparse
import csv
import json
from collections import defaultdict

import wsg
from keyword_map import col, num, read_rows

# Rough organic CTR by average position (Estimated; published industry studies vary widely).
CTR_CURVE = [(1.5, 0.20), (2.5, 0.12), (3.5, 0.08), (5.5, 0.05), (10.5, 0.025)]


def gsc_pages(path):
    pages = defaultdict(lambda: {"clicks": 0.0, "impressions": 0.0, "pos_x_impr": 0.0, "queries": []})
    for r in read_rows(path):
        pg = col(r, "page", "landing page", "top pages", "url", "address")
        if not pg:
            continue
        a = pages[wsg.norm(pg)]
        c, i, pos = num(col(r, "clicks")) or 0, num(col(r, "impressions")) or 0, num(col(r, "position", "average position"))
        a["clicks"] += c
        a["impressions"] += i
        a["pos_x_impr"] += (pos or 0) * i
        q = col(r, "query", "top queries", "queries")
        if q:
            a["queries"].append({"query": q, "impressions": i, "clicks": c, "position": pos})
    return pages


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot")
    ap.add_argument("--csv")
    ap.add_argument("--gsc")
    ap.add_argument("--min-impressions", type=float, default=100)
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

    ctr_rows = None
    if args.gsc:
        ctr_rows = []
        by_url = {wsg.norm(r["url"]): r for r in rows}
        for u, a in gsc_pages(args.gsc).items():
            if a["impressions"] < args.min_impressions or u not in by_url:
                continue
            pos = a["pos_x_impr"] / a["impressions"] if a["impressions"] else None
            ctr = a["clicks"] / a["impressions"]
            typical = next((t for lim, t in CTR_CURVE if pos and pos <= lim), None)
            r = by_url[u]
            row = {"url": r["url"], "impressions": int(a["impressions"]), "clicks": int(a["clicks"]), "ctr": round(ctr, 4), "position": round(pos, 1) if pos else None,
                   "typical_ctr_estimated": typical, "title": r["title"], "description": r["description"],
                   "top_queries": [q["query"] for q in sorted(a["queries"], key=lambda q: -q["impressions"])[:5]]}
            ctr_rows.append(row)
            if typical and ctr < typical / 2:
                findings.append(wsg.finding("review", "Low click-through for its position", r["url"],
                                            {k: row[k] for k in ("impressions", "ctr", "position", "typical_ctr_estimated", "title", "top_queries")}, "seo-suite",
                                            "Rewrite the title and description to match the top queries and promise what the page delivers", "ctr-low"))
        ctr_rows.sort(key=lambda r: -r["impressions"])

    src = defaultdict(int)
    for r in rows:
        src[f"title:{r['title_source']}"] += 1
        src[f"description:{r['description_source']}"] += 1
    out = {"snapshot": args.snapshot, "pages_checked": len(rows), "sources": dict(src) if snap.get("access") == "wp-cli" else "not measured (snapshot taken without --wp)",
           "findings": wsg.sort_findings(findings), "rows": rows}
    if ctr_rows is not None:
        out["click_through"] = ctr_rows
    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["url"])
            w.writeheader()
            w.writerows(rows)
        out["csv"] = args.csv
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
