#!/usr/bin/env python3
"""Map keywords to existing WordPress URLs, find gaps, cannibalization, and striking-distance queries. Read-only.

  python3 keyword_map.py SNAPSHOT --keywords keywords.csv
  python3 keyword_map.py SNAPSHOT --gsc search-console-queries-pages.csv
  python3 keyword_map.py SNAPSHOT --keywords kw.csv --gsc gsc.csv --min-impressions 50

keywords.csv: a 'keyword' column (or one keyword per line), optional 'volume', 'difficulty', 'intent'.
gsc.csv: Search Console export with query and page columns plus clicks, impressions, ctr, position
(header names are matched loosely: "Top queries", "Query", "Landing page", "Page", ...).
No keyword volumes are invented: without a keyword file or export, volume and position are "not measured".
"""
import argparse
import csv
import json
import re
from collections import defaultdict

import wsg

INTENT = [
    ("transactional", r"\b(buy|price|prices|cheap|deal|deals|discount|coupon|order|shop|for sale|near me|delivery|hire|quote)\b"),
    ("commercial", r"\b(best|top|vs|versus|review|reviews|compare|comparison|alternative|alternatives)\b"),
    ("informational", r"\b(how|what|why|when|where|who|guide|tips|ideas|examples|meaning|tutorial|learn|can|does|is)\b"),
]


def intent_of(kw):
    for name, rx in INTENT:
        if re.search(rx, kw.lower()):
            return name
    return "unclear"


def read_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        sample = fh.read(4096)
        fh.seek(0)
        if "," not in sample and "\t" not in sample:
            return [{"keyword": l.strip()} for l in fh if l.strip()]
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh, dialect=dialect)]


def col(row, *names):
    for n in names:
        for k, v in row.items():
            if k == n or k.replace("_", " ") == n:
                return v
    return None


def num(v):
    try:
        return float(str(v).replace("%", "").replace(",", ""))
    except (TypeError, ValueError):
        return None


def page_terms(p):
    o = p.get("object") or {}
    slug = re.sub(r"[-/]", " ", re.sub(r"^https?://[^/]+", "", p["final_url"]))
    title = re.split(r" [-–|] ", p.get("title") or "")[0]
    focus = (p.get("stored") or {}).get("focus_keyword") or ""
    return {"title": wsg.tokens(title), "h1": wsg.tokens(" ".join(p.get("h1") or [])), "slug": wsg.tokens(slug), "focus": wsg.tokens(focus), "type": o.get("type"), "kind": o.get("kind")}


def score(kw_tokens, pt):
    if not kw_tokens:
        return 0.0
    kt = set(kw_tokens)
    def cov(ts):
        return len(kt & set(ts)) / len(kt) if ts else 0.0
    return round(0.35 * cov(pt["title"]) + 0.25 * cov(pt["h1"]) + 0.2 * cov(pt["slug"]) + 0.2 * (1.0 if pt["focus"] and kt <= set(pt["focus"]) else cov(pt["focus"])), 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot")
    ap.add_argument("--keywords")
    ap.add_argument("--gsc")
    ap.add_argument("--min-impressions", type=float, default=20)
    ap.add_argument("--cluster-threshold", type=float, default=0.5)
    args = ap.parse_args()
    snap = wsg.load_json(args.snapshot)
    pages = [p for p in snap["pages"] if p.get("status") == 200 and "title" in p and "noindex" not in ",".join(p.get("robots") or []).lower()]
    pt = {p["final_url"]: page_terms(p) for p in pages}
    shop = any(v["type"] == "product" for v in pt.values()) or any("woocommerce" in (p.get("body_class") or "") for p in pages)

    kws = {}
    if args.keywords:
        for r in read_rows(args.keywords):
            k = (col(r, "keyword", "keywords", "query", "term") or "").strip()
            if k:
                kws[k.lower()] = {"keyword": k, "volume": num(col(r, "volume", "search volume", "avg. monthly searches")), "difficulty": num(col(r, "difficulty", "kd", "keyword difficulty")),
                                  "intent": (col(r, "intent") or intent_of(k)).lower()}
    gsc = []
    if args.gsc:
        for r in read_rows(args.gsc):
            q = col(r, "query", "top queries", "queries", "search query")
            pg = col(r, "page", "landing page", "top pages", "url", "address")
            if not q:
                continue
            gsc.append({"query": q.lower(), "page": pg, "clicks": num(col(r, "clicks")) or 0, "impressions": num(col(r, "impressions")) or 0,
                        "ctr": num(col(r, "ctr")), "position": num(col(r, "position", "average position"))})
            if q.lower() not in kws:
                kws[q.lower()] = {"keyword": q, "volume": None, "difficulty": None, "intent": intent_of(q), "from": "gsc"}

    # cluster
    order = sorted(kws.values(), key=lambda k: -(k["volume"] or 0))
    clusters = []
    for k in order:
        kt = wsg.tokens(k["keyword"])
        best = None
        buying = {"commercial", "transactional"}
        for c in clusters:
            j = wsg.jaccard(kt, c["tokens"])
            shared = len(set(kt) & set(c["tokens"]))
            if (k["intent"] in buying) != (c["keywords"][0]["intent"] in buying) or (k["intent"] in buying and k["intent"] != c["keywords"][0]["intent"]):
                continue
            if shared < min(2, len(set(kt)), len(set(c["tokens"]))):
                continue
            if j >= args.cluster_threshold and (not best or j > best[0]):
                best = (j, c)
        if best:
            best[1]["keywords"].append(k)
        else:
            clusters.append({"head": k["keyword"], "tokens": kt, "keywords": [k]})

    by_query = defaultdict(list)
    for g in gsc:
        by_query[g["query"]].append(g)

    F, mapping = [], []
    for c in clusters:
        qs = [k["keyword"].lower() for k in c["keywords"]]
        gsc_pages = defaultdict(float)
        for q in qs:
            for g in by_query.get(q, []):
                if g["page"]:
                    gsc_pages[g["page"]] += g["clicks"] * 10 + g["impressions"]
        cand = sorted(((score(c["tokens"], terms), u) for u, terms in pt.items()), reverse=True)[:3]
        if gsc_pages:
            url = max(gsc_pages, key=gsc_pages.get)
            basis = "search-console"
        elif cand and cand[0][0] >= 0.45:
            url, basis = cand[0][1], "on-page match"
        else:
            url, basis = None, None
        intent = c["keywords"][0]["intent"]
        vol = sum(k["volume"] or 0 for k in c["keywords"]) if any(k["volume"] for k in c["keywords"]) else None
        row = {"cluster": c["head"], "keywords": [k["keyword"] for k in c["keywords"]], "volume": vol if vol is not None else "not measured", "intent": intent,
               "mapped_url": url, "basis": basis, "alternatives": [{"url": u, "score": s} for s, u in cand if u != url and s >= 0.3]}
        if url:
            t = pt.get(url, {}).get("type")
            if intent == "transactional" and t == "post":
                F.append(wsg.finding("medium", "Transactional keyword mapped to a blog post", url, c["head"], "content",
                                     "A product, product category, or service page fits buying intent better" if shop else "A service or landing page fits buying intent better", "intent-mismatch"))
            if intent == "informational" and t == "product":
                F.append(wsg.finding("low", "Informational keyword mapped to a product page", url, c["head"], "content", "A guide that links to the product usually ranks better", "intent-mismatch"))
        else:
            row["gap"] = "new " + ("product category or product" if shop and intent == "transactional" else "post" if intent in ("informational", "commercial") else "page")
            F.append(wsg.finding("review", "No existing page targets this cluster", evidence={"cluster": c["head"], "keywords": row["keywords"][:8], "volume": row["volume"]}, owner="content", fix=f"Create a {row['gap']}", code="gap"))
        mapping.append(row)

    # cannibalization from Search Console
    for q, rows in by_query.items():
        tot = sum(r["impressions"] for r in rows)
        sharing = [r for r in rows if r["page"] and tot and r["impressions"] / tot >= 0.1]
        if len(sharing) > 1 and tot >= args.min_impressions:
            F.append(wsg.finding("high", "Several URLs compete for the same query", [r["page"] for r in sharing], {"query": q, "impressions": tot, "split": {r["page"]: r["impressions"] for r in sharing}},
                                 "content", "Pick one URL; merge or differentiate the others and link them to it", "cannibalization-gsc"))
    # on-site cannibalization (titles and focus keywords)
    urls = list(pt)
    for i, a in enumerate(urls):
        for b in urls[i + 1:]:
            A, B = pt[a], pt[b]
            if (A["kind"] == "term") != (B["kind"] == "term") and not ({A["type"], B["type"]} == {"product", "product_cat"}):
                continue
            same_focus = A["focus"] and A["focus"] == B["focus"]
            j = wsg.jaccard(A["title"], B["title"])
            if same_focus or (j >= 0.6 and len(set(A["title"]) & set(B["title"])) >= 2):
                pair = {A["type"], B["type"]}
                code = "cannibalization-product-category" if pair == {"product", "product_cat"} else "cannibalization-onsite"
                F.append(wsg.finding("medium", "Two pages target the same topic" + (" (product and its category)" if code.endswith("category") else ""), [a, b],
                                     {"title_overlap": round(j, 2), "same_focus_keyword": bool(same_focus)}, "content", code=code))

    # striking distance
    sd = []
    for g in gsc:
        if g["position"] and 8 <= g["position"] <= 20 and g["impressions"] >= args.min_impressions:
            sd.append(g)
    sd.sort(key=lambda g: -g["impressions"])
    for g in sd[:25]:
        F.append(wsg.finding("review", "Striking-distance query (position 8-20)", g["page"], {k: g[k] for k in ("query", "impressions", "clicks", "position")}, "content",
                             "Work the query into the title, H1, or a subheading; add a section that answers it; add internal links with it as anchor", "striking-distance"))

    print(json.dumps({"snapshot": args.snapshot, "pages_considered": len(pages), "keywords": len(kws), "clusters": len(clusters),
                      "inputs": {"keywords": args.keywords or "not supplied", "search_console": args.gsc or "not supplied"},
                      "findings": wsg.sort_findings(F), "mapping": mapping}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
