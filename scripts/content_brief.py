#!/usr/bin/env python3
"""Refresh brief for one post or page: outline, staleness signals, query coverage, competitor heading gaps,
a short E-E-A-T checklist, and the edit path for the builder that stores the content. Read-only.

  python3 content_brief.py https://example.com/post/
  python3 content_brief.py https://example.com/post/ --keyword "widget cleaning" --gsc page-queries.csv
  python3 content_brief.py https://example.com/post/ --compare https://competitor.example/a/ --compare https://other.example/b/
  python3 content_brief.py https://example.com/post/ --wp "wp --path=/srv/site"     # + builder format and editable text

--gsc takes a Search Console Queries export filtered to this page (query, clicks, impressions, position), or a
Queries+Pages export (rows for other pages are ignored).
"""
import argparse
import datetime as dt
import json
import re

import wsg
from fetch import analyze, fetch
from keyword_map import col, num, read_rows

FRESH = re.compile(r"\b(as of|this year|currently|right now|latest|new for|updated for|in (?:20\d\d))\b", re.I)


def outline(a):
    return [f"H{h['level']} {h['text']}" for h in a["headings"] if h["text"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--keyword")
    ap.add_argument("--gsc")
    ap.add_argument("--compare", action="append", default=[])
    ap.add_argument("--wp")
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    args = ap.parse_args()

    r = fetch(args.url)
    if r["error"] or r["status"] != 200:
        print(json.dumps({"url": args.url, "error": r["error"] or f"HTTP {r['status']}"}))
        return
    a = analyze(r["body"], r["url"])
    text_blocks = [b for b in a["text_blocks"] if not b["type"].startswith("h")]
    body = " ".join(b["text"] for b in text_blocks)
    head_text = " ".join(h["text"] for h in a["headings"])
    brief = {"url": args.url, "title": a["title"], "h1": a["h1"], "word_count": a["word_count"], "outline": outline(a),
             "published": a["published"], "modified": a["modified"], "images": len(a["images"]),
             "internal_links": len([l for l in a["links"]["internal"] if not l["chrome"]]), "external_links": len(a["links"]["external"]),
             "schema": sorted({t for b in a["jsonld"] for t in b["types"]})}
    signals = []

    # staleness
    mod = a["modified"] or a["published"]
    if mod:
        try:
            age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(mod.replace("Z", "+00:00"))).days
            brief["days_since_modified"] = age
            if age > 365:
                signals.append({"signal": "not updated in over a year", "evidence": f"{age} days since {mod}"})
        except ValueError:
            pass
    else:
        brief["days_since_modified"] = "not measured (no article:modified_time on the page)"
    dated, seen = [], set()
    for b in text_blocks + [{"type": "h", "text": h["text"]} for h in a["headings"]]:
        for sent in re.split(r"(?<=[.!?])\s+", b["text"]):
            years = [int(y) for y in re.findall(r"\b(20[0-3]\d)\b", sent) if int(y) < args.year]
            if years and sent not in seen:
                seen.add(sent)
                dated.append({"year": min(years), "context": sent, "where": "heading" if b["type"] == "h" else "body"})
    if dated:
        signals.append({"signal": "past years mentioned", "evidence": dated[:15]})
    fresh = [m.group(0) for m in FRESH.finditer(body)]
    if fresh:
        signals.append({"signal": "time-sensitive phrases to re-verify", "evidence": sorted(set(fresh))[:15]})
    prices = re.findall(r"[$€£]\s?\d[\d,.]*", body)
    if prices:
        signals.append({"signal": "prices to re-verify", "evidence": sorted(set(prices))[:15]})
    brief["staleness"] = signals

    # query coverage
    if args.gsc:
        rows = []
        for row in read_rows(args.gsc):
            q = col(row, "query", "top queries", "queries")
            pg = col(row, "page", "landing page", "url")
            if q and (not pg or wsg.norm(pg) == wsg.norm(r["url"])):
                rows.append({"query": q, "impressions": num(col(row, "impressions")) or 0, "clicks": num(col(row, "clicks")) or 0, "position": num(col(row, "position"))})
        cover_head = set(wsg.tokens(head_text + " " + (a["title"] or "")))
        cover_body = set(wsg.tokens(body))
        qc = []
        for q in sorted(rows, key=lambda x: -x["impressions"]):
            qt = set(wsg.tokens(q["query"]))
            qc.append(dict(q, in_headings=bool(qt) and qt <= cover_head, in_body=bool(qt) and qt <= cover_body))
        brief["queries"] = qc[:40]
        brief["queries_missing_from_page"] = [q["query"] for q in qc if not q["in_body"]][:20]
        brief["queries_body_only"] = [q["query"] for q in qc if q["in_body"] and not q["in_headings"]][:20]
    else:
        brief["queries"] = "not measured (no Search Console export supplied)"

    if args.keyword:
        kt = set(wsg.tokens(args.keyword))
        brief["keyword"] = {"keyword": args.keyword, "in_title": kt <= set(wsg.tokens(a["title"])), "in_h1": kt <= set(wsg.tokens(" ".join(a["h1"]))),
                            "in_subheadings": any(kt <= set(wsg.tokens(h["text"])) for h in a["headings"] if h["level"] in (2, 3)),
                            "in_first_100_words": kt <= set(wsg.tokens(" ".join(body.split()[:100])))}

    # competitors
    comp = []
    mine = set(wsg.tokens(head_text + " " + body))
    for cu in args.compare:
        cr = fetch(cu)
        if cr["status"] != 200:
            comp.append({"url": cu, "error": cr["error"] or f"HTTP {cr['status']}"})
            continue
        ca = analyze(cr["body"], cr["url"])
        subs = [h["text"] for h in ca["headings"] if h["level"] in (2, 3) and h["text"]]
        missing = [h for h in subs if (lambda t: t and len(t & mine) / len(t) < 0.5)(set(wsg.tokens(h)))]
        comp.append({"url": cu, "word_count": ca["word_count"], "subheadings": subs[:40], "subheadings_not_covered": missing[:20],
                     "schema": sorted({t for b in ca["jsonld"] for t in b["types"]})})
    brief["competitors"] = comp or "not supplied"

    # E-E-A-T and answer-readiness checklist
    graph_types = {t for b in a["jsonld"] for t in b["types"]}
    lower = r["body"].lower()
    brief["checklist"] = {
        "author_shown": bool(re.search(r'class="[^"]*(author|byline)[^"]*"|rel="author"', lower)) or "Person" in graph_types,
        "date_shown": bool(re.search(r"<time\b", lower)),
        "summary_near_top": bool(text_blocks) and len(text_blocks[0]["text"].split()) <= 80 and len(text_blocks[0]["text"].split()) >= 20,
        "faq_section": any(re.search(r"\?$", h["text"]) for h in a["headings"]) or "FAQPage" in graph_types,
        "cites_sources": len(a["links"]["external"]) > 0,
        "first_hand_signals": bool(re.search(r"\b(we tested|i tested|in our tests|we measured|our team|hands-on|i've used|we used)\b", body.lower())),
        "images_with_alt": len(a["images"]) > 0 and all(i["alt"] for i in a["images"]),
        "subheadings_per_300_words": round(len([h for h in a["headings"] if h["level"] in (2, 3)]) / max(1, a["word_count"] / 300), 2),
    }

    # builder path
    if args.wp:
        try:
            obj = wsg.run_php(args.wp, "wp_object.php", "resolve", r["url"])["objects"].get(r["url"], {})
            brief["object"] = obj
            if obj.get("kind") == "post":
                ext = wsg.run_php(args.wp, "builder_content.php", "extract", obj["id"])
                brief["builder"] = {k: ext.get(k) for k in ("format", "writable", "why_not", "word_count")}
                texts = [t["text"] for t in ext.get("text") or []]
                heads = [h["text"] for h in ext.get("headings") or []]
                brief["editable_dated_text"] = [{"find": d["context"].strip(), "where": d["where"], "in_stored_content": any(d["context"].strip() in t for t in texts + heads),
                                                 "note": None if any(d["context"].strip() in t for t in texts + heads) else "Not in the stored content: the theme or a template prints it (for example the post title); edit the title instead"} for d in dated[:10]]
                brief["edit_path"] = ("builder_content.php edit %d (replace_text, set_heading_level, add_link); dry run first" % obj["id"]) if ext.get("writable") else \
                    f"Read-only in v1 ({ext.get('format')}): produce the diff and the user applies it in the builder"
                if obj.get("type") == "product":
                    brief["edit_path"] += ". Products: long description only through this path; short description through woo_catalog.php set short"
        except RuntimeError as e:
            brief["wp_error"] = str(e)[:300]
    print(json.dumps(brief, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
