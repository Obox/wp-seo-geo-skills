#!/usr/bin/env python3
"""Internal link graph from a crawl snapshot: orphans, weak pages, click depth, broken and redirected links,
anchor text, and link suggestions with ready-to-dry-run add_link edits. Read-only.

  python3 link_graph.py SNAPSHOT
  python3 link_graph.py SNAPSHOT --target https://example.com/page/   # suggestions for one page only
  python3 link_graph.py SNAPSHOT --max-suggestions 5

Only links in the content area count as editorial links (nav, header, footer, and aside links are "chrome").
Click depth uses every link, chrome included, because crawlers follow menus too.
"""
import argparse
import json
import re
from collections import defaultdict, deque

import wsg

GENERIC = {"click here", "here", "read more", "more", "this", "link", "learn more", "this page", "continue reading"}


def phrases(text, n_min=2, n_max=5):
    """Candidate anchor phrases from a title: the full title and its 2-5 word runs without stop words at the edges."""
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", text or "")
    out = []
    if 1 < len(words) <= 8:
        out.append(" ".join(words))
    for n in range(min(n_max, len(words)), n_min - 1, -1):
        for i in range(len(words) - n + 1):
            run = words[i:i + n]
            if run[0].lower() in wsg.STOP or run[-1].lower() in wsg.STOP:
                continue
            out.append(" ".join(run))
    return list(dict.fromkeys(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot")
    ap.add_argument("--target")
    ap.add_argument("--max-suggestions", type=int, default=3, help="per target page")
    ap.add_argument("--weak", type=int, default=2, help="pages with fewer content inbound links than this get suggestions")
    ap.add_argument("--link-cap", type=int, default=300)
    args = ap.parse_args()
    snap = wsg.load_json(args.snapshot)
    base = snap["base"]
    home = wsg.norm(base + "/")

    pages = {}
    for p in snap["pages"]:
        if p.get("status") == 200 and "title" in p:
            pages[wsg.norm(p["final_url"])] = p
    def indexable(p):
        robots = (",".join(p.get("robots") or []) + "," + (p.get("x_robots") or "")).lower()
        c = (p.get("canonical") or [None])[0]
        return "noindex" not in robots and not (c and wsg.norm(c) != wsg.norm(p["final_url"]))

    def is_listing(p):
        bc = set((p.get("body_class") or "").split())
        return bool(bc & {"archive", "blog", "search", "post-type-archive", "woocommerce-shop", "tax-product_cat"}) or (p.get("object") or {}).get("kind") in ("home", "term", "archive", "author", "date")

    inbound = defaultdict(list)
    listing_in = defaultdict(int)
    chrome_in = defaultdict(int)
    graph = defaultdict(set)
    anchors = defaultdict(lambda: defaultdict(int))
    for src, p in pages.items():
        for l in p.get("links") or []:
            t = wsg.norm(l["href"].split("#")[0])
            if t == src or t not in pages:
                continue
            graph[src].add(t)
            if l["chrome"]:
                chrome_in[t] += 1
            elif is_listing(p):
                listing_in[t] += 1
            else:
                inbound[t].append({"from": p["final_url"], "text": l["text"]})
                anchors[t][l["text"].strip().lower()] += 1

    depth = {home: 0} if home in pages else {}
    q = deque(depth)
    while q:
        u = q.popleft()
        for v in graph[u]:
            if v not in depth:
                depth[v] = depth[u] + 1
                q.append(v)

    F = []
    content_types = ("post", "page", "product", None)
    report = []
    for u, p in pages.items():
        if u == home or not indexable(p):
            continue
        o = p.get("object") or {}
        n_in = len({i["from"] for i in inbound[u]})
        row = {"url": p["final_url"], "object": f"{o.get('kind')} {o.get('id')}" if o.get("id") else None, "type": o.get("type"),
               "content_inbound": n_in, "listing_inbound": listing_in[u], "chrome_inbound": chrome_in[u], "depth": depth.get(u), "in_sitemap": p.get("in_sitemap")}
        report.append(row)
        if o.get("type") not in content_types and o.get("kind") != "term":
            continue
        if n_in == 0:
            via = [k for k, v in (("menus/footer", chrome_in[u]), ("archive listings", listing_in[u])) if v]
            title = "Orphan page: no editorial links from other posts or pages" + (f" (only {' and '.join(via)})" if via else "")
            if depth.get(u) is None:
                title += "; not reachable from the home page at all"
            F.append(wsg.finding("high" if not via or depth.get(u) is None else "medium", title, p["final_url"],
                                 {"listing_inbound": listing_in[u], "chrome_inbound": chrome_in[u], "depth": depth.get(u)}, "content", code="orphan"))
        elif depth.get(u) is None:
            F.append(wsg.finding("medium", "Linked from other pages but not reachable from the home page", p["final_url"], owner="content", code="unreachable"))
        elif depth[u] > 3:
            F.append(wsg.finding("medium", f"Deep page: {depth[u]} clicks from the home page", p["final_url"], owner="content", code="deep"))
        gen = {a: c for a, c in anchors[u].items() if a in GENERIC}
        if gen:
            F.append(wsg.finding("low", "Generic anchor text pointing here", p["final_url"], gen, "content", code="anchor-generic"))

    links = wsg.check_links(snap, cap=args.link_cap)
    for t, l in links.items():
        if (l.get("status") or 0) >= 400 or l.get("error"):
            F.append(wsg.finding("high", "Broken internal link", l["url"], {"status": l.get("status") or l.get("error"), "linked_from": l["sources"][:10]}, "content",
                                 "Point it at the right page with replace_text, or remove the link in the editor", "broken"))
        elif l.get("redirects"):
            F.append(wsg.finding("low", "Internal link goes through a redirect", l["url"], {"final": l.get("final"), "linked_from": l["sources"][:10]}, "content", code="redirect"))

    # Suggestions
    texts = {u: p.get("text_sample") or "" for u, p in pages.items()}
    already = {u: {wsg.norm(l["href"].split("#")[0]) for l in p.get("links") or []} for u, p in pages.items()}
    targets = [r for r in report if r["content_inbound"] < args.weak]
    if args.target:
        targets = [r for r in report if wsg.norm(r["url"]) == wsg.norm(args.target)]
    suggestions = []
    for r in targets:
        tu = wsg.norm(r["url"])
        tp = pages[tu]
        cands = phrases(tp.get("title", "").split(" – ")[0].split(" - ")[0].split(" | ")[0])
        for h in (tp.get("h1") or [])[:1]:
            cands += phrases(h)
        fk = (tp.get("stored") or {}).get("focus_keyword")
        if fk:
            cands = [fk] + cands
        cands = [c for c in dict.fromkeys(cands) if len(c) >= 8]
        found = []
        ttok = set(wsg.tokens(tp.get("title")))
        for su, text in texts.items():
            if su == tu or tu in already.get(su, set()) or not indexable(pages[su]):
                continue
            low = text.lower()
            for c in cands:
                i = low.find(c.lower())
                if i < 0:
                    continue
                exact = text[i:i + len(c)]
                sp = pages[su]
                if any(exact.lower() in (l.get("text") or "").lower() for l in sp.get("links") or []):
                    continue
                rel = wsg.jaccard(ttok, wsg.tokens(sp.get("title")))
                so = sp.get("object") or {}
                found.append({"source": sp["final_url"], "source_object": f"{so.get('kind')} {so.get('id')}" if so.get("id") else None,
                              "source_owner": so.get("owner"), "phrase": exact, "relevance": round(rel + len(c.split()) * 0.1, 2),
                              "edit": {"op": "add_link", "find": exact, "url": tp["final_url"]}})
                break
        found.sort(key=lambda x: -x["relevance"])
        if found:
            suggestions.append({"target": r["url"], "content_inbound": r["content_inbound"], "candidates": found[: args.max_suggestions]})
        elif r["content_inbound"] == 0:
            suggestions.append({"target": r["url"], "content_inbound": 0, "candidates": [], "note": "No existing page mentions this page's title words; write a sentence that links here in a related post."})

    print(json.dumps({"snapshot": args.snapshot, "pages": len(pages), "findings": wsg.sort_findings(F), "suggestions": suggestions,
                      "pages_table": sorted(report, key=lambda r: (r["content_inbound"], -(r["depth"] or 99))),
                      "note": "Each suggestion's edit is input for builder_content.php edit <source post id> (dry run first). The phrase must occur exactly once in unlinked body text; the script refuses otherwise."},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
